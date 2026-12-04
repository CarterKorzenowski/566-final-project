"""The behavior gate. A candidate passes only if it behaves exactly like the starting version on four kinds of checks:

1. tests       smolagents' own test suite: no test that passed on the starting version may fail
2. traces      15 deterministic agent scenarios driven by a scripted model (behavior_harness.py): every recorded
               step, message, tool call, error and token count must be byte-for-byte identical
3. recording   characterization recording (characterize.py): ~12,700 recorded inputs to the LLM-reply parsers,
               the tool-call parser, ToolCallingAgent runs and the sandbox encoder must give identical results
4. targeted    targeted tests through the public API (phase 3, 'public' marker): no new failures

All four are compared with the same checks run once on the starting version (the "reference").
The gate also records what a tests-only gate would have said (`tests_only_pass`), for the gate comparison.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

from .common import PACKAGE, TOOLS, git, read_json, run, venv_python, write_json
from .metrics import package_functions

PYTEST = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "pytest_datadir.plugin", "-p", "pytest_timeout",
          "-p", "anyio", "--timeout", "120"]
SKIP = ["--ignore=tests/test_all_docs.py", "--ignore=tests/test_vision_web_browser.py"]
PYTEST_ENV = {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}


# ---------------------------------------------------------------------------------------------- the checks


def junit_results(path):
    """test id -> 'passed' | 'failed' | 'skipped', plus failure messages."""
    status, messages = {}, {}
    if not Path(path).exists():
        return status, messages
    for case in ET.parse(path).getroot().iter("testcase"):
        test_id = f"{case.get('classname')}::{case.get('name')}"
        state = "passed"
        for child in case:
            if child.tag in ("failure", "error"):
                state = "failed"
                messages[test_id] = ((child.get("message") or "") + "\n" + (child.text or "")).strip()
            elif child.tag == "skipped":
                state = "skipped"
        status[test_id] = state
    return status, messages


def run_checks(repo, out_dir, harness_runs=1):
    """Run every check on the checked-out code and keep the raw outputs in out_dir. Returns timings."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    py = venv_python(repo)
    timings = {}
    code, text, seconds = run([py, "-c", "import smolagents, smolagents.agents, smolagents.models, "
                                         "smolagents.local_python_executor, smolagents.remote_executors"], cwd=repo)
    (out / "import.txt").write_text(text)
    timings["import_ok"] = code == 0
    if code != 0:
        return timings
    code, text, timings["tests_s"] = run(
        [py, *PYTEST, "tests", *SKIP, f"--junitxml={out / 'junit.xml'}"], cwd=repo, env=PYTEST_ENV, timeout=2400
    )
    (out / "pytest.txt").write_text(text)
    code, text, timings["traces_s"] = run(
        [py, TOOLS / "behavior_harness.py", "--out", out / "behavior.json", "--runs", harness_runs],
        cwd=repo, timeout=1800,
    )
    (out / "behavior.txt").write_text(text)
    code, text, timings["recording_s"] = run(
        [py, TOOLS / "characterize.py", "--out", out / "recording.json"], cwd=out, timeout=1800
    )
    (out / "recording.txt").write_text(text)
    code, text, timings["targeted_s"] = run(
        [py, "-m", "pytest", TOOLS / "targeted_tests", "-q", "-p", "no:cacheprovider", "-m", "public",
         f"--junitxml={out / 'targeted.xml'}"],
        cwd=repo, env=PYTEST_ENV, timeout=1200,
    )
    (out / "targeted.txt").write_text(text)
    return timings


def prepare_reference(repo, ref, ref_dir, harness_runs=1):
    """Run the checks once on the starting version. Cached: delete ref_dir to redo it."""
    ref_dir = Path(ref_dir)
    marker = ref_dir / "reference.json"
    commit = git(repo, "rev-parse", ref).strip()
    if marker.exists() and read_json(marker).get("commit") == commit:
        return
    git(repo, "checkout", "-q", "--force", ref)
    timings = run_checks(repo, ref_dir, harness_runs)
    if not timings.get("import_ok"):
        raise SystemExit(f"The starting version {ref} does not import: see {ref_dir / 'import.txt'}")
    write_json(ref_dir / "functions.json", package_functions(repo))
    write_json(marker, {"ref": ref, "commit": commit, **timings})


# ---------------------------------------------------------------------------------------------- comparison


def _flatten(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _flatten(item, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _flatten(item, f"{path}[{index}]")
    else:
        yield path, value


def _short(text, width=160):
    text = str(text)
    return text if len(text) <= width else text[:width] + "..."


def trace_differences(reference, candidate, limit=6):
    base, cand = dict(_flatten(reference)), dict(_flatten(candidate))
    lines = []
    for path in sorted(set(base) | set(cand)):
        if base.get(path, "<missing>") != cand.get(path, "<missing>"):
            lines.append(f"    `{path}`: expected {_short(base.get(path, '<missing>'))!r}, "
                         f"got {_short(cand.get(path, '<missing>'))!r}")
    return lines[:limit] + ([f"    ... and {len(lines) - limit} more"] if len(lines) > limit else [])


def recording_differences(reference, candidate, limit=8):
    total, examples = 0, []
    for section, ref_items in reference.items():
        cand_items = candidate.get(section, {})
        if not isinstance(ref_items, dict):
            if ref_items != cand_items:
                total += 1
                examples.append(f"    {section}: differs")
            continue
        for key in sorted(set(ref_items) | set(cand_items)):
            if ref_items.get(key) != cand_items.get(key):
                total += 1
                if len(examples) < limit:
                    examples.append(f"    {section} input {_short(key, 100)!r}: expected "
                                    f"{_short(ref_items.get(key))}, got {_short(cand_items.get(key))}")
    count = sum(len(v) if isinstance(v, dict) else 1 for v in reference.values())
    return total, count, examples


def evaluate(ref_dir, out_dir, timings):
    """Compare a candidate's check outputs with the reference. Returns the evidence dict, including the
    feedback text that goes back to the LLM if the candidate fails."""
    ref, out = Path(ref_dir), Path(out_dir)
    ev = {"import_ok": timings.get("import_ok", False)}
    ev.update({k: round(v, 1) for k, v in timings.items() if k.endswith("_s")})
    feedback = []
    if not ev["import_ok"]:
        text = (out / "import.txt").read_text()
        ev.update(tests_only_pass=False, behavior_preserved=False)
        ev["feedback"] = "The package no longer imports:\n```\n" + text[-2500:] + "\n```"
        return ev

    # 1. tests
    ref_status, _ = junit_results(ref / "junit.xml")
    cand_status, messages = junit_results(out / "junit.xml")
    passed_before = {t for t, s in ref_status.items() if s == "passed"}
    regressions = sorted(t for t in passed_before if cand_status.get(t) != "passed")
    ev["tests_passed_reference"] = len(passed_before)
    ev["tests_passed"] = sum(s == "passed" for s in cand_status.values())
    ev["test_regressions"] = len(regressions)
    ev["tests_only_pass"] = not regressions and bool(cand_status)
    if not cand_status:
        feedback.append("The test suite could not run (no results). Last lines of its output:\n```\n"
                        + (out / "pytest.txt").read_text()[-2000:] + "\n```")
    elif regressions:
        feedback.append(f"{len(regressions)} tests passed before your change and fail now. The first ones:")
        for test_id in regressions[:5]:
            message = messages.get(test_id, "missing from the results (collection error?)")
            feedback.append(f"- `{test_id}`\n```\n{message[-1200:]}\n```")

    # 2. traces
    try:
        ref_b, cand_b = read_json(ref / "behavior.json"), read_json(out / "behavior.json")
        differing = [s for s, d in ref_b["digests"].items() if cand_b["digests"].get(s) != d]
        ev["traces_total"] = len(ref_b["digests"])
        ev["traces_identical"] = ev["traces_total"] - len(differing)
        if differing:
            feedback.append(f"{len(differing)} of {ev['traces_total']} recorded agent scenarios (a scripted model "
                            "drives real agents) now behave differently:")
            for scenario in differing[:4]:
                feedback.append(f"- scenario `{scenario}`:")
                feedback += trace_differences(ref_b["traces"].get(scenario), cand_b["traces"].get(scenario))
    except (FileNotFoundError, ValueError, KeyError):
        ev["traces_total"], ev["traces_identical"] = 15, 0
        differing = ["(harness crashed)"]
        feedback.append("The behavior scenarios crashed:\n```\n" + (out / "behavior.txt").read_text()[-2000:]
                        + "\n```")

    # 3. recording
    try:
        total, count, examples = recording_differences(read_json(ref / "recording.json"),
                                                       read_json(out / "recording.json"))
        ev["recording_cases"], ev["recording_differences"] = count, total
        if total:
            feedback.append(f"{total} of {count} recorded input/output cases now give a different result:")
            feedback += examples
    except (FileNotFoundError, ValueError):
        ev["recording_cases"], ev["recording_differences"] = 0, -1
        feedback.append("The characterization recording crashed:\n```\n"
                        + (out / "recording.txt").read_text()[-2000:] + "\n```")

    # 4. targeted
    ref_t, _ = junit_results(ref / "targeted.xml")
    cand_t, t_messages = junit_results(out / "targeted.xml")
    t_regressions = sorted(t for t, s in ref_t.items() if s == "passed" and cand_t.get(t) != "passed")
    ev["targeted_regressions"] = len(t_regressions)
    if t_regressions:
        feedback.append(f"{len(t_regressions)} targeted behavior tests now fail:")
        for test_id in t_regressions[:3]:
            feedback.append(f"- `{test_id}`\n```\n{t_messages.get(test_id, '')[-800:]}\n```")

    ev["behavior_preserved"] = (
        ev["tests_only_pass"] and not differing and ev["recording_differences"] == 0 and not t_regressions
    )
    ev["feedback"] = "\n".join(feedback)
    return ev


def check_candidate(repo, ref_dir, out_dir, harness_runs=1):
    timings = run_checks(repo, out_dir, harness_runs)
    ev = evaluate(ref_dir, out_dir, timings)
    write_json(Path(out_dir) / "evidence.json", ev)
    return ev


def changed_source_files(repo, base):
    return [p for p in git(repo, "diff", "--name-only", base, "--", PACKAGE).split()]
