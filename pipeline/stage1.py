"""Stage 1: the LLM reads the most complex functions of smolagents and the ranked patterns, and picks where each
pattern should be tried. Its answer is JSON, checked against the real code; the result is the checklist (plan.json).
"""

import json
import re
from pathlib import Path

from .common import log, write_json
from .metrics import hotspots, resolve_target
from .patterns import PATTERNS, RANKED, normalize, ranking_table

EXCERPT_LINES = 45


def excerpt(repo, f):
    lines = (Path(repo) / f["file"]).read_text().splitlines()
    body = lines[f["start"] - 1 : f["end"]]
    shown = body[:EXCERPT_LINES]
    numbered = "\n".join(shown)
    more = f"\n    # ... {len(body) - len(shown)} more lines" if len(body) > len(shown) else ""
    return f"### {f['file']} :: {f['qualname']}  (CCN {f['ccn']}, cognitive {f['cognitive']}, {f['nloc']} lines)\n" \
           f"```python\n{numbered}{more}\n```"


def build_prompt(repo, candidates, order, per_pattern):
    table = ["| # | File | Function | CCN | Cognitive | Lines |", "|---|---|---|---|---|---|"]
    for i, f in enumerate(candidates, 1):
        table.append(f"| {i} | {f['file']} | {f['qualname']} | {f['ccn']} | {f['cognitive']} | {f['nloc']} |")
    excerpts = "\n\n".join(excerpt(repo, f) for f in candidates)
    example = [{"pattern": order[0], "function": candidates[0]["qualname"], "file": candidates[0]["file"],
                "reason": "one sentence on why this pattern fits this function"}]
    return f"""## Role
You are a software architect planning behavior-preserving refactorings of `smolagents` (Hugging Face's agent
framework, Python). Another step will carry out each refactoring; you only choose where.

## Design patterns, in order of priority
This ranking comes from our earlier experiments on this code base:

{ranking_table(order)}

## Candidate functions
These are the most complex functions in the package (CCN = cyclomatic complexity):

{chr(10).join(table)}

{excerpts}

## Task
For each of the {len(order)} patterns, choose up to {per_pattern} functions from the table above where applying
that pattern would reduce complexity without changing behavior. Rules:
- Only choose functions from the table, and use their names exactly as written in the "Function" column.
- Choose a pattern for a function only if the function's code really has the shape the pattern is for.
- Each function may appear at most once in your whole answer.
- Prefer functions with high CCN where the pattern removes most branches.

## Output format
Answer with a JSON array only, no other text. Each element looks like this:
```json
{json.dumps(example, indent=2)}
```
Order the array by pattern priority, then by how much you expect the refactoring to help.
"""


def parse_answer(text):
    """The first JSON array in the answer, tolerating code fences and trailing commas."""
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("[")
    if start < 0:
        raise ValueError("no JSON array in the answer")
    depth, end = 0, None
    for i in range(start, len(text)):
        if text[i] == "[":
            depth += 1
        elif text[i] == "]":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        raise ValueError("the JSON array is not closed")
    raw = re.sub(r",\s*([\]}])", r"\1", text[start:end])
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("the answer is not a JSON array")
    return data


def validate(entries, functions, allowed, order, per_pattern):
    plan, problems, used, per = [], [], set(), {}
    for entry in entries:
        if not isinstance(entry, dict):
            problems.append(f"not an object: {entry!r}")
            continue
        pattern = normalize(str(entry.get("pattern", "")))
        if pattern not in order:
            problems.append(f"unknown pattern {entry.get('pattern')!r}")
            continue
        name = str(entry.get("function", ""))
        if entry.get("file") and "::" not in name:
            name = f"{entry['file']}::{name}"
        f = resolve_target(functions, name)
        if f is None or (f["file"], f["qualname"]) not in allowed:
            problems.append(f"{entry.get('function')!r} is not one of the candidate functions")
            continue
        if (f["file"], f["qualname"]) in used:
            problems.append(f"{f['qualname']} was chosen twice; kept the first")
            continue
        if per.get(pattern, 0) >= per_pattern:
            problems.append(f"more than {per_pattern} functions for {pattern}; kept the first ones")
            continue
        used.add((f["file"], f["qualname"]))
        per[pattern] = per.get(pattern, 0) + 1
        plan.append({"pattern": pattern, "file": f["file"], "qualname": f["qualname"], "ccn": f["ccn"],
                     "reason": str(entry.get("reason", ""))[:400]})
    plan.sort(key=lambda item: order.index(item["pattern"]))  # stable: keeps the LLM's order within a pattern
    return plan, problems


def run_stage1(repo, llm, out_dir, order=RANKED, top=15, per_pattern=2):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    candidates = hotspots(repo, top=top)
    allowed = {(f["file"], f["qualname"]) for f in candidates}
    write_json(out / "candidates.json", candidates)
    messages = [{"role": "user", "content": build_prompt(repo, candidates, order, per_pattern)}]
    (out / "prompt.md").write_text(messages[0]["content"])
    usage_total, plan, problems = {"input_tokens": 0, "output_tokens": 0, "llm_seconds": 0}, [], []
    for attempt in (1, 2):
        text, usage = llm.chat(messages, step_id=f"stage1-attempt{attempt}")
        for k in usage_total:
            usage_total[k] += usage.get(k, 0)
        (out / f"response{attempt}.md").write_text(text)
        messages.append({"role": "assistant", "content": text})
        try:
            new_plan, new_problems = validate(parse_answer(text), candidates, allowed, order, per_pattern)
        except ValueError as e:
            new_plan, new_problems = [], [f"could not read the answer as JSON: {e}"]
        if attempt == 1 or len(new_plan) > len(plan):  # keep the better of the two answers
            plan, problems = new_plan, new_problems
        else:
            problems = problems + [f"retry: {p}" for p in new_problems]
        missing = [p for p in order if not any(item["pattern"] == p for item in plan)]
        if plan and not problems:
            break
        if attempt == 2:
            break
        if attempt == 1:
            messages.append({"role": "user", "content": (
                "Your answer had these problems:\n- " + "\n- ".join(problems or ["no usable entries"])
                + (f"\nNo function was chosen for: {', '.join(missing)}." if missing else "")
                + "\nAnswer again with the corrected JSON array only, using function names exactly as in the table."
            )})
            (out / "prompt_retry.md").write_text(messages[-1]["content"])
    result = {"model": llm.name, "order": order, "plan": plan, "problems": problems, "usage": usage_total,
              "patterns_without_target": [p for p in order if not any(i["pattern"] == p for i in plan)]}
    write_json(out / "plan.json", result)
    log(f"stage 1: {len(plan)} targets ({', '.join(i['pattern'] + ' -> ' + i['qualname'] for i in plan)})")
    if problems:
        log(f"stage 1 problems: {problems}")
    return result


__all__ = ["run_stage1", "PATTERNS"]
