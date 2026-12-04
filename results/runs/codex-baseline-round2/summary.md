# Run codex-baseline-round2

Model `codex`, start `run/codex-baseline`, pattern order: Chain of Responsibility, Strategy, Factory, Command.

Wall time 13.6 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Chain of Responsibility | `src/smolagents/local_python_executor.py::evaluate_call` | 34 | yes (attempt 1) |
| 2 | Chain of Responsibility | `src/smolagents/models.py::get_clean_message_list` | 16 | yes (attempt 1) |
| 3 | Strategy | `src/smolagents/agents.py::CodeAgent._step_stream` | 21 | yes (attempt 3) |
| 4 | Strategy | `src/smolagents/local_python_executor.py::evaluate_augassign` | 15 | yes (attempt 1) |
| 5 | Factory | `src/smolagents/tools.py::tool` | 16 | yes (attempt 1) |
| 6 | Factory | `src/smolagents/utils.py::instance_to_source` | 30 | yes (attempt 1) |
| 7 | Command | `src/smolagents/local_python_executor.py::evaluate_class_def` | 24 | yes (attempt 1) |
| 8 | Command | `src/smolagents/local_python_executor.py::evaluate_condition` | 15 | yes (attempt 1) |

**Patterns applied and kept: 4** (Chain of Responsibility, Command, Factory, Strategy); steps kept: 8 of 8.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 471 | 503 |
| nloc | 7059 | 7129 |
| avg_ccn | 3.953 | 3.746 |
| max_ccn | 34 | 28 |
| fns_ccn_gt10 | 36 | 35 |
| fns_ccn_gt15 | 12 | 9 |
| avg_cognitive | 4.338 | 4.006 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 32 | 28 |
| avg_mi | 41.17 | 41.02 |
| duplication_pct | 0.34 | 0.34 |
| classes_lcom4_gt1 | 14 | 14 |
| avg_instability | 0.451 | 0.451 |
| pylint_smells_total | 107 | 121 |

## Full validation of the final code

Tests passing 900 (start 900), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
