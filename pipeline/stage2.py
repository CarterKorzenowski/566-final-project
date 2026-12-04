"""Stage 2: apply the checklist one item at a time. Each item is one pattern on one function.

For each item: the LLM rewrites the target function (and may add module-level classes); the script splices the
answer in, checks it statically, commits it, and runs the gate. A candidate is kept only if behavior is preserved
AND the target got simpler. Otherwise the gate's findings go back to the LLM (at most `max_repairs` times), and
if it still fails the code is reset to the last kept commit. Every kept step starts from the previous one.
"""

import ast
import csv
import re
import shutil
import textwrap
import time
from pathlib import Path

from .common import commit_all, git, log, reset_to, run, venv_python, write_json
from .gate import check_candidate
from .metrics import find_function, package_functions, step_metrics
from .patterns import PATTERNS

FIELDS = [
    "run", "model", "start", "order", "step", "pattern", "file", "function", "attempt", "label", "accepted",
    "invalid_reason", "tests_passed", "test_regressions", "traces_identical", "recording_differences",
    "targeted_regressions", "tests_only_pass", "behavior_preserved", "structural_gain",
    "target_ccn_before", "target_ccn_after", "target_cognitive_before", "target_cognitive_after",
    "target_nloc_before", "target_nloc_after", "new_functions", "new_max_ccn", "new_nloc",
    "other_changed_functions", "input_tokens", "output_tokens", "llm_seconds", "gate_seconds", "commit",
]


class InvalidAnswer(Exception):
    pass


# ---------------------------------------------------------------------------------------------- prompt


def _source(repo, f):
    lines = (Path(repo) / f["file"]).read_text().splitlines()
    return "\n".join(lines[f["start"] - 1 : f["end"]])


def _context(repo, f):
    path = Path(repo) / f["file"]
    lines = path.read_text().splitlines()
    tree = ast.parse("\n".join(lines))
    imports = [ast.get_source_segment("\n".join(lines), n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    parts = ["Imports at the top of the file:\n```python\n" + "\n".join(imports)[:3000] + "\n```"]
    if "." in f["qualname"]:
        cls_name = f["qualname"].split(".")[0]
        cls = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name), None)
        if cls is not None:
            header = lines[cls.lineno - 1]
            methods = [n.name for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            parts.append(f"The function is a method of this class:\n```python\n{header}\n    # methods: "
                         f"{', '.join(methods)}\n```")
    name = f["qualname"].split(".")[-1]
    callers = []
    for p in sorted((Path(repo) / "src").rglob("*.py")):
        for no, line in enumerate(p.read_text().splitlines(), 1):
            if re.search(rf"\b{re.escape(name)}\(", line) and not line.lstrip().startswith(("def ", "async def ")):
                callers.append(f"{p.relative_to(repo)}:{no}: {line.strip()[:140]}")
    if callers:
        parts.append("Where it is called (keep these calls working):\n" + "\n".join(callers[:15]))
    return "\n\n".join(parts)


def build_prompt(repo, item, f):
    p = PATTERNS[item["pattern"]]
    return f"""## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **{item['pattern']}** pattern to `{f['qualname']}` in `{f['file']}`
(cyclomatic complexity {f['ccn']}, cognitive complexity {f['cognitive']}, {f['nloc']} lines).
Why this target was chosen: {item.get('reason') or 'it has the shape this pattern is for'}

## How to apply {item['pattern']} here
{p['guide']}

## The function to refactor
```python
{_source(repo, f)}
```

## Context
{_context(repo, f)}

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `{f['qualname'].split('.')[-1]}` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `{f['qualname'].split('.')[-1]}` must be clearly simpler (fewer branches).
4. New classes, functions and constants go in the "NEW MODULE CODE" block; they are inserted at module level in the
   same file, just before the code that uses them. Do not use names that are not defined or imported.
5. No new third-party dependencies. Do not change any other function and do not touch the tests.

## Output format
Reply with exactly these two sections and nothing else before them:

### NEW MODULE CODE
```python
# new classes / functions / constants / imports needed by the new version (or just "# none")
```

### NEW FUNCTION
```python
# the complete new version of {f['qualname'].split('.')[-1]}, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.
"""


# ---------------------------------------------------------------------------------------------- applying an answer


def _code_blocks(text):
    """(heading above it, code) for every fenced code block."""
    blocks = []
    # Fences count only at the start of a line (up to 3 spaces, as in CommonMark). A fence inside the code, such as
    # a ```py example in an indented docstring, must not end the block.
    for m in re.finditer(r"^[ ]{0,3}```[ \t]*(?:python|py)?[ \t]*\n(.*?)^[ ]{0,3}```[ \t]*$", text, re.S | re.M):
        before = text[: m.start()]
        heading = re.findall(r"(?im)^\s*#+\s*(.+?)\s*$", before)
        blocks.append((heading[-1].upper() if heading else "", m.group(1)))
    return blocks


def _parse(code):
    code = textwrap.dedent(code).strip("\n")
    try:
        return code, ast.parse(code)
    except SyntaxError as e:
        raise InvalidAnswer(f"Your code has a syntax error: {e.msg} (line {e.lineno} of the block)") from None


def split_answer(text, name):
    """Return (module_code, function_code). Accepts the two-section format, and also a single block that holds the
    new classes and the function together."""
    blocks = _code_blocks(text)
    if not blocks:
        raise InvalidAnswer("Your answer has no ```python code blocks.")
    module_parts, function_code = [], None
    for heading, code in blocks:
        code, tree = _parse(code)
        lines = code.splitlines()
        targets = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        if targets and function_code is None and ("MODULE" not in heading or len(blocks) == 1):
            node = targets[-1]
            first = min([d.lineno for d in node.decorator_list] + [node.lineno])
            function_code = "\n".join(lines[first - 1 : node.end_lineno])
            rest = lines[: first - 1] + lines[node.end_lineno :]
            if "\n".join(rest).strip():
                module_parts.append("\n".join(rest))
        else:
            if code.strip() and code.strip().lower() not in ("# none", "none", "pass"):
                module_parts.append(code)
    if function_code is None:
        raise InvalidAnswer(f"Your answer has no new version of `{name}` (a `def {name}(` in a code block).")
    module_code = "\n\n".join(module_parts).strip()
    if module_code:
        tree = _parse(module_code)[1]
        clash = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        if clash:
            raise InvalidAnswer(f"`{name}` is defined twice in your answer.")
    return module_code, function_code


def _signature(node):
    return ast.dump(node.args), [ast.dump(d) for d in node.decorator_list], isinstance(node, ast.AsyncFunctionDef)


def _find_node(tree, qualname):
    body, node = tree.body, None
    for part in qualname.split("."):
        node = next((n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                     and n.name == part), None)
        if node is None:
            return None
        body = node.body
    return node


def apply_answer(repo, f, module_code, function_code):
    path = Path(repo) / f["file"]
    original = path.read_text()
    lines = original.splitlines()
    old_node = _find_node(ast.parse(original), f["qualname"])
    new_function = textwrap.indent(function_code, " " * f["indent"])
    imports, other = [], []
    for line in module_code.splitlines():
        (imports if re.match(r"(import |from \S+ import )", line) and not line.startswith(" ") else other).append(line)
    other_code = "\n".join(other).strip("\n")
    # bottom-up so that earlier line numbers stay valid
    lines[f["start"] - 1 : f["end"]] = new_function.splitlines()
    if other_code:
        lines[f["top_start"] - 1 : f["top_start"] - 1] = other_code.splitlines() + ["", ""]
    tree = ast.parse(original)
    existing = set(original.splitlines())
    new_imports = [i for i in imports if i not in existing]
    if new_imports:
        last = max((n.end_lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))), default=0)
        lines[last:last] = new_imports
    new_text = "\n".join(lines) + "\n"
    try:
        new_tree = ast.parse(new_text)
    except SyntaxError as e:
        raise InvalidAnswer(f"After inserting your code, {f['file']} has a syntax error: {e.msg} at line {e.lineno}. "
                            "Check the indentation of your code.") from None
    new_node = _find_node(new_tree, f["qualname"])
    if new_node is None:
        raise InvalidAnswer(f"After inserting your code, `{f['qualname']}` no longer exists.")
    if _signature(new_node) != _signature(old_node):
        raise InvalidAnswer(f"The signature or decorators of `{f['qualname']}` changed. Keep them exactly:\n"
                            f"```python\n{chr(10).join(original.splitlines()[f['start'] - 1 : f['def_line']])}\n```")
    path.write_text(new_text)


def static_check(repo, file):
    """Undefined names and redefinitions (pyflakes rules through ruff), when ruff is available."""
    ruff = shutil.which("ruff") or str(Path(venv_python(repo)).parent / "ruff")
    if not Path(ruff).exists():
        return
    code, text, _ = run([ruff, "check", "--no-cache", "--select", "F821,F811,F823", "--output-format",
                         "concise", file], cwd=repo)
    problems = [line for line in text.splitlines() if re.search(r":\d+:\d+: ", line)]
    if code not in (0, 1):
        raise RuntimeError(f"ruff failed: {text[-500:]}")
    if problems:
        raise InvalidAnswer("The new code uses names that are not defined (or redefines names):\n"
                            + "\n".join(problems[:10]))


# ---------------------------------------------------------------------------------------------- the loop


def label_of(row):
    if row.get("invalid_reason"):
        return "INVALID"
    if not row.get("behavior_preserved"):
        return "NOT A REFACTORING"
    if not row.get("structural_gain"):
        return "NO STRUCTURAL GAIN"
    return "REFACTORING"


def gain_feedback(m):
    return (f"Behavior is preserved, but the refactoring does not make the code simpler enough: the target's "
            f"cyclomatic complexity went from {m['target_ccn_before']} to {m['target_ccn_after']} and its cognitive "
            f"complexity from {m['target_cognitive_before']} to {m['target_cognitive_after']}; the most complex new "
            f"function has CCN {m['new_max_ccn']}. The target's CCN must drop, its cognitive complexity must not "
            f"rise, and no new function may be as complex as the original target.")


def run_stage2(repo, llm, plan, run_dir, ref_dir, meta, max_repairs=2, harness_runs=1):
    run_dir = Path(run_dir)
    csv_path = run_dir / "runs.csv"
    new_file = not csv_path.exists()
    handle = csv_path.open("a", newline="")
    writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
    if new_file:
        writer.writeheader()
    functions = package_functions(repo)
    originals = {}
    for item in plan:
        f = find_function(functions, item["file"], item["qualname"])
        originals[(item["file"], item["qualname"])] = _source(repo, f) if f else None
    kept = []
    for step, item in enumerate(plan, 1):
        functions = package_functions(repo)
        f = find_function(functions, item["file"], item["qualname"])
        key = (item["file"], item["qualname"])
        base = {**meta, "step": step, "pattern": item["pattern"], "file": item["file"], "function": item["qualname"]}
        if f is None or _source(repo, f) != originals[key]:
            log(f"step {step}: {item['qualname']} was already changed by an earlier step; skipped")
            writer.writerow({**base, "attempt": 0, "label": "SKIPPED", "accepted": False,
                             "invalid_reason": "changed by an earlier step"})
            handle.flush()
            continue
        snapshot = git(repo, "rev-parse", "HEAD").strip()
        step_dir = run_dir / f"step{step:02d}-{item['pattern'].replace(' ', '')}-{item['qualname']}"
        messages = [{"role": "user", "content": build_prompt(repo, item, f)}]
        accepted = False
        for attempt in range(1, max_repairs + 2):
            att_dir = step_dir / f"attempt{attempt}"
            att_dir.mkdir(parents=True, exist_ok=True)
            (att_dir / "prompt.md").write_text(messages[-1]["content"])
            t0 = time.time()
            try:
                text, usage = llm.chat(messages, step_id=f"step{step:02d}-attempt{attempt}")
            except Exception as e:  # noqa: BLE001  (a model or network failure ends this step, not the run)
                text, usage = "", {"input_tokens": 0, "output_tokens": 0, "llm_seconds": round(time.time() - t0, 1)}
                (att_dir / "llm_error.txt").write_text(repr(e))
            (att_dir / "response.md").write_text(text)
            messages.append({"role": "assistant", "content": text})
            row = {**base, "attempt": attempt, **{k: usage.get(k) for k in ("input_tokens", "output_tokens",
                                                                             "llm_seconds")}}
            reset_to(repo, snapshot)
            feedback = None
            try:
                if not text.strip():
                    raise InvalidAnswer("The model returned no answer.")
                module_code, function_code = split_answer(text, f["qualname"].split(".")[-1])
                apply_answer(repo, f, module_code, function_code)
                static_check(repo, f["file"])
            except InvalidAnswer as e:
                row["invalid_reason"] = str(e).splitlines()[0][:200]
                feedback = str(e)
            if feedback is None:
                commit = commit_all(repo, f"step {step} attempt {attempt}: {item['pattern']} on {item['qualname']} "
                                          f"({meta['model']})")
                (att_dir / "diff.patch").write_text(git(repo, "diff", snapshot, commit))
                g0 = time.time()
                ev = check_candidate(repo, ref_dir, att_dir / "gate", harness_runs)
                row["gate_seconds"] = round(time.time() - g0, 1)
                if not ev["import_ok"]:
                    row["invalid_reason"] = "package does not import"
                m = step_metrics(functions, package_functions(repo), f)
                write_json(att_dir / "metrics.json", m)
                row.update({k: ev.get(k) for k in ("tests_passed", "test_regressions", "traces_identical",
                                                   "recording_differences", "targeted_regressions",
                                                   "tests_only_pass", "behavior_preserved")})
                row.update(m)
                row["commit"] = commit
                if ev.get("behavior_preserved") and m["structural_gain"]:
                    accepted = True
                elif not ev.get("behavior_preserved"):
                    feedback = ("Your refactoring was applied and tested, and it does NOT preserve behavior.\n\n"
                                + ev.get("feedback", ""))
                else:
                    feedback = gain_feedback(m)
            row["label"] = label_of(row)
            row["accepted"] = accepted
            writer.writerow(row)
            handle.flush()
            log(f"step {step} ({item['pattern']} -> {item['qualname']}) attempt {attempt}: {row['label']}"
                + (f" [{row['invalid_reason']}]" if row.get("invalid_reason") else ""))
            if accepted:
                git(repo, "tag", "-f", f"{meta['run']}-step{step:02d}")
                kept.append({**item, "commit": row["commit"], "attempts": attempt})
                break
            if attempt <= max_repairs:
                messages.append({"role": "user", "content": feedback + "\n\nSend a corrected answer in the same "
                                 "format (both sections, complete code), written against the ORIGINAL function "
                                 "shown in the first message."})
        if not accepted:
            reset_to(repo, snapshot)
            log(f"step {step}: not accepted; reset to the last kept commit")
        (step_dir / "conversation.md").write_text(
            "\n\n".join(f"===== {m['role']} =====\n\n{m['content']}" for m in messages))
    handle.close()
    return kept
