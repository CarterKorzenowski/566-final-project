# Run codex-hand-rep2

Model `codex`, start `hand`, pattern order: Chain of Responsibility, Strategy, Factory, Command.

Wall time 11.6 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Chain of Responsibility | `src/smolagents/serialization.py::SafeSerializer.from_json_safe` | 28 | no |
| 2 | Chain of Responsibility | `src/smolagents/local_python_executor.py::evaluate_call` | 34 | yes (attempt 1) |
| 3 | Strategy | `src/smolagents/_function_type_hints_utils.py::_parse_type_hint` | 19 | yes (attempt 1) |
| 4 | Strategy | `src/smolagents/models.py::get_clean_message_list` | 16 | yes (attempt 2) |
| 5 | Factory | `src/smolagents/tools.py::tool` | 16 | yes (attempt 1) |
| 6 | Factory | `src/smolagents/remote_executors.py::DockerExecutor.__init__` | 18 | yes (attempt 1) |

Patterns the model found no target for: Command.

**Patterns applied and kept: 3** (Chain of Responsibility, Factory, Strategy); steps kept: 5 of 6.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 473 | 503 |
| nloc | 7006 | 7091 |
| avg_ccn | 3.941 | 3.777 |
| max_ccn | 34 | 30 |
| fns_ccn_gt10 | 38 | 35 |
| fns_ccn_gt15 | 15 | 11 |
| avg_cognitive | 4.355 | 4.087 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 34 | 31 |
| avg_mi | 45.2 | 44.94 |
| duplication_pct | 0.35 | 0.34 |
| classes_lcom4_gt1 | 17 | 21 |
| avg_instability | 0.469 | 0.469 |
| pylint_smells_total | 115 | 111 |

## Full validation of the final code

Tests passing 934 (start 927), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
