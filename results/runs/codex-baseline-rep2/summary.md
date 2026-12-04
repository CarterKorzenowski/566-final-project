# Run codex-baseline-rep2

Model `codex`, start `baseline`, pattern order: Chain of Responsibility, Strategy, Factory, Command.

Wall time 13.2 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Chain of Responsibility | `src/smolagents/local_python_executor.py::evaluate_ast` | 58 | yes (attempt 1) |
| 2 | Chain of Responsibility | `src/smolagents/serialization.py::SafeSerializer.to_json_safe` | 43 | yes (attempt 1) |
| 3 | Strategy | `src/smolagents/models.py::get_clean_message_list` | 16 | yes (attempt 1) |
| 4 | Strategy | `src/smolagents/_function_type_hints_utils.py::_parse_type_hint` | 19 | yes (attempt 1) |
| 5 | Factory | `src/smolagents/serialization.py::SafeSerializer.from_json_safe` | 28 | no |
| 6 | Factory | `src/smolagents/remote_executors.py::DockerExecutor.__init__` | 18 | yes (attempt 1) |
| 7 | Command | `src/smolagents/local_python_executor.py::evaluate_import` | 16 | yes (attempt 1) |
| 8 | Command | `src/smolagents/models.py::agglomerate_stream_deltas` | 17 | yes (attempt 1) |

**Patterns applied and kept: 4** (Chain of Responsibility, Command, Factory, Strategy); steps kept: 7 of 8.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 418 | 469 |
| nloc | 6965 | 7130 |
| avg_ccn | 4.431 | 4.134 |
| max_ccn | 58 | 57 |
| fns_ccn_gt10 | 40 | 39 |
| fns_ccn_gt15 | 18 | 13 |
| avg_cognitive | 5.05 | 4.531 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 36 | 34 |
| avg_mi | 41.62 | 41.07 |
| duplication_pct | 0.35 | 0.34 |
| classes_lcom4_gt1 | 14 | 18 |
| avg_instability | 0.451 | 0.451 |
| pylint_smells_total | 119 | 112 |

## Full validation of the final code

Tests passing 900 (start 893), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
