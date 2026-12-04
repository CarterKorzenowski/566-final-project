# Metrics and decision rules

Every number in the final report comes from one of the tables below. The pipeline writes one row per attempt to
`runs/<run>/runs.csv`; `report.py` turns all runs into the report tables.

## 1. Does the step keep behavior? (the gate)

All checks are compared with the same checks run once on the starting version (baseline or hand-refactored).

| Metric | What it is | Pass when |
|---|---|---|
| `test_regressions` | smolagents tests that passed on the start and fail now (about 900 tests) | 0 |
| `traces_identical` | of 15 agent scenarios driven by a scripted model, how many give a byte-identical trace (every step, message, tool call, error, token count) | 15 of 15 |
| `recording_differences` | of about 12,700 recorded inputs (LLM-reply parsing, tool-call parsing, ToolCallingAgent runs, sandbox encoding), how many give a different result or error | 0 |
| `targeted_regressions` | targeted tests through the public API (from Phase 3) that now fail | 0 |
| `behavior_preserved` | all four checks pass | true |
| `tests_only_pass` | what a gate that only runs the test suite would say | (logged for comparison) |

## 2. Does the step make the code simpler? (structure)

Measured on the target function, which keeps its name and signature, and on the code the step adds.

| Metric | What it is |
|---|---|
| `target_ccn_before` / `_after` | cyclomatic complexity of the target (lizard): the number of independent paths |
| `target_cognitive_before` / `_after` | cognitive complexity of the target (SonarSource rules): how hard it is to read |
| `target_nloc_before` / `_after` | lines of code of the target, without blanks and comments |
| `new_functions`, `new_nloc` | functions and lines the step added (handlers, strategies, factories, commands) |
| `new_max_ccn` | complexity of the most complex added function |
| `structural_gain` | **target CCN went down, target cognitive did not go up, and no added function is as complex as the old target** |

## 3. The label of each attempt

| Label | Rule | Kept? |
|---|---|---|
| REFACTORING | behavior preserved and structural gain | yes |
| NO STRUCTURAL GAIN | behavior preserved, no structural gain | no |
| NOT A REFACTORING | behavior changed (any gate check failed) | no |
| INVALID | the answer could not be used: no code, syntax error, signature changed, undefined names, package does not import | no |

A step that is not kept gets the gate's findings as feedback, at most twice (3 attempts in total). Then the code is
reset to the last kept commit and the next checklist item starts.

## 4. The whole run (final code against the start)

| Metric | Source |
|---|---|
| Patterns applied and kept, steps kept, acceptance rate (kept / attempts) | runs.csv |
| Attempts per kept step, kept on the first attempt | runs.csv |
| Package: average and maximum CCN, functions with CCN > 10 and > 15, average cognitive complexity, lines of code | pipeline/metrics.py |
| Package: maintainability index, duplication %, instability, classes with LCOM4 > 1, pylint design smells | tools/structural_metrics.py (Phase 2 tool) |
| Full validation of the final code: tests, 15 scenarios x 5 runs, recording, targeted tests | runs/<run>/final/ |

## 5. Cost (operational)

| Metric | What it is |
|---|---|
| `input_tokens`, `output_tokens` | tokens sent to and received from the model per attempt |
| `llm_seconds` | time the model took per attempt |
| `gate_seconds` | time the gate took per attempt |
| scenario run time | time and peak memory of the 15 scenarios, start against final (`final/behavior.json`, `ops`) |

## 6. Experiments, and the table each one fills

| Experiment | Runs | Report table |
|---|---|---|
| Main run | each model from `baseline` and from `hand` | Runs, By pattern, Kept steps, Package metrics |
| Gate comparison | all candidates of all runs | Gate comparison |
| Order check | one model with `--order reversed --plan <main run's plan>` | Runs, By pattern |
| Repeatability | the main run again with `--seed` 1 and 2 | Runs |
| Failure analysis | all attempts | Why attempts failed |
