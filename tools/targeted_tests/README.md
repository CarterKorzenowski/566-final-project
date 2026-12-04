# Targeted tests for the risks the LLM flagged

In each R1–R5 response, the LLM ended with a list of "behavior-preservation risks that reviewers should check". The Phase 2 test suite and harness did not check most of them. These 64 tests check each testable risk directly, so that the classifications rest on evidence instead of on the LLM's own argument.

Every test pins the **baseline** behavior (smolagents v1.26.0, 96f33fa). When the file is run against a version, a failing test means that version behaves differently from the baseline on that edge case. Each test's docstring quotes the risk it comes from.

## Files

| File | What it is |
|---|---|
| `test_flagged_risks.py` | The tests, grouped by refactoring (R1 model adapters, R2 interpreter dispatch, R3 persistence, R4 sandbox encoder, R5 executor factory) plus namespace checks for all of them. |
| `golden_namespaces.json` | Public names of the six touched modules in the baseline, recorded by `record_golden.py`. |
| `record_golden.py` | Re-records `golden_namespaces.json`. Run it with the baseline checked out. |
| `conftest.py` | Stores each test's markers in the junit file, so `summarize.py` can count public and seam failures. |
| `run_targeted.sh` | Runs the tests against all eight versions (it checks each branch out in turn) and writes one junit file per version. |
| `summarize.py` | Turns those junit files into the Markdown table in `results/targeted/summary.md`. |
| `pytest.ini`, `ruff.toml` | Marker definitions and the project's lint rules. |

## Markers

- `r1` to `r5`: the refactoring whose risk list the test comes from.
- `public`: behavior reachable through the public API, such as return values, exceptions and top-level names.
- `seam`: internal access points, such as attributes of a module or `unittest.mock.patch` targets inside smolagents. Whether a seam counts as "observable behavior" is a decision for the team (see `../README.md`).

## How to run

```bash
# one version: check it out in the smolagents repo, then
cd <smolagents repo>
PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest <this folder> -q -p no:cacheprovider

# all versions, then the summary table
./run_targeted.sh <smolagents repo> <results dir>
python3 summarize.py <results dir> <results dir>/summary.md
```

## Results (2026-10-27)

| Version | Tests | Public failures | Seam failures | What differs from the baseline |
|---|---|---|---|---|
| baseline | 64/64 | 0 | 0 | - |
| R1 | 62/64 | 2 | 0 | `OpenAIModel` (and Azure) no longer raise `AttributeError` for a stream event that has no `usage` attribute (risk 2 in the response) |
| R1b (Phase 3 variant) | 64/64 | 0 | 0 | none |
| R2 attempts 1 and 2 | 63/64 | 0 | 1 | Patching `local_python_executor.evaluate_call` no longer changes dispatch (risk 2) |
| R3 | 60/64 | 0 | 4 | `patch("smolagents.agents.make_init_file" / "snapshot_download" / "create_repo" ...)` no longer intercepts save and Hub I/O (risk 1); new submodule attribute `smolagents.agent_persistence` |
| R4 attempt 1 | 50/64 | 14 | 0 | 7 final-answer types, in both pickle modes (risks 1 and 2) |
| R4 attempt 2 | 64/64 | 0 | 0 | none |
| R5 | 56/64 | 0 | 8 | The five executor classes are no longer attributes of `smolagents.agents`, and patching them there has no effect (risk 1); new submodule attribute `smolagents.executor_factory` |
| R4s (Phase 3, intentional change) | 62/64 | 2 | 0 | `PurePath` final answers are now encoded as `Path`, as declared |
| R7 (Phase 3, intentional change) | 64/64 | 0 | 0 | none (its change is in an error message these tests do not check) |

What we learned:
1. **Every testable risk the LLM disclosed was real.** Each one produced a measurable difference. The risks it argued were harmless (laziness, call targets, subclasses, `TypeError` for unhashable types, operation counting) all held.
2. **The LLM also made a false claim it did not list as a risk.** R3 and R5 both say the new module "is not added to the top-level namespace" because it is imported under a private alias. In Python, importing a submodule always sets it as an attribute of its package, and smolagents has no `__all__`, so `from smolagents import *` exports it too. This is harmless, but the claim is wrong. The harness's public-API scenario ignores submodules on purpose, so only `test_top_level_submodules_unchanged` shows it.
3. **Tests built from the LLM's risk list miss what the LLM did not know.** R2 attempt 1 dropped the `@safer_eval` security decorator, and it passes 63 of the 64 targeted tests. Only the existing suite and the harness caught that.
4. **R1 repeats the R4 pattern on a small scale.** The R1 prompt pointed out that the copies had drifted (`event.usage` against `getattr`). The candidate merged them anyway and listed this as a risk. The difference shows only for event objects that the `openai` SDK never produces. R1b keeps the difference as a setting of its translator, and it passes all 64 tests.
