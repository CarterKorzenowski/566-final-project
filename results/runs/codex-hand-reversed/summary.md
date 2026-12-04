# Run codex-hand-reversed

Model `codex`, start `hand`, pattern order: Command, Factory, Strategy, Chain of Responsibility.

Wall time 13.1 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Command | `src/smolagents/local_python_executor.py::evaluate_import` | 16 | yes (attempt 1) |
| 2 | Command | `src/smolagents/local_python_executor.py::evaluate_class_def` | 24 | yes (attempt 1) |
| 3 | Factory | `src/smolagents/tools.py::tool` | 16 | yes (attempt 1) |
| 4 | Factory | `src/smolagents/remote_executors.py::DockerExecutor.__init__` | 18 | yes (attempt 1) |
| 5 | Strategy | `src/smolagents/models.py::get_clean_message_list` | 16 | yes (attempt 1) |
| 6 | Strategy | `src/smolagents/agents.py::MultiStepAgent.run` | 16 | no |
| 7 | Chain of Responsibility | `src/smolagents/serialization.py::SafeSerializer.from_json_safe` | 28 | no |
| 8 | Chain of Responsibility | `src/smolagents/_function_type_hints_utils.py::_parse_type_hint` | 19 | yes (attempt 1) |

**Patterns applied and kept: 4** (Chain of Responsibility, Command, Factory, Strategy); steps kept: 6 of 8.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 473 | 512 |
| nloc | 7006 | 7105 |
| avg_ccn | 3.941 | 3.725 |
| max_ccn | 34 | 34 |
| fns_ccn_gt10 | 38 | 36 |
| fns_ccn_gt15 | 15 | 9 |
| avg_cognitive | 4.355 | 3.969 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 34 | 30 |
| avg_mi | 45.2 | 44.92 |
| duplication_pct | 0.35 | 0.34 |
| classes_lcom4_gt1 | 17 | 21 |
| avg_instability | 0.469 | 0.469 |
| pylint_smells_total | 115 | 128 |

## Full validation of the final code

Tests passing 934 (start 927), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
