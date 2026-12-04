# Run codex-baseline-reversed

Model `codex`, start `baseline`, pattern order: Command, Factory, Strategy, Chain of Responsibility.

Wall time 14.3 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Command | `src/smolagents/local_python_executor.py::evaluate_import` | 16 | yes (attempt 1) |
| 2 | Command | `src/smolagents/models.py::agglomerate_stream_deltas` | 17 | yes (attempt 1) |
| 3 | Factory | `src/smolagents/tools.py::Tool.validate_arguments` | 25 | yes (attempt 2) |
| 4 | Factory | `src/smolagents/remote_executors.py::DockerExecutor.__init__` | 18 | yes (attempt 1) |
| 5 | Strategy | `src/smolagents/agents.py::CodeAgent._step_stream` | 21 | no |
| 6 | Strategy | `src/smolagents/_function_type_hints_utils.py::_parse_type_hint` | 19 | yes (attempt 1) |
| 7 | Chain of Responsibility | `src/smolagents/local_python_executor.py::evaluate_ast` | 58 | yes (attempt 1) |
| 8 | Chain of Responsibility | `src/smolagents/serialization.py::SafeSerializer.to_json_safe` | 43 | yes (attempt 1) |

**Patterns applied and kept: 4** (Chain of Responsibility, Command, Factory, Strategy); steps kept: 7 of 8.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 418 | 496 |
| nloc | 6965 | 7048 |
| avg_ccn | 4.431 | 3.804 |
| max_ccn | 58 | 34 |
| fns_ccn_gt10 | 40 | 37 |
| fns_ccn_gt15 | 18 | 12 |
| avg_cognitive | 5.05 | 4.125 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 36 | 33 |
| avg_mi | 41.62 | 41.17 |
| duplication_pct | 0.35 | 0.34 |
| classes_lcom4_gt1 | 14 | 14 |
| avg_instability | 0.451 | 0.451 |
| pylint_smells_total | 119 | 107 |

## Full validation of the final code

Tests passing 900 (start 893), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
