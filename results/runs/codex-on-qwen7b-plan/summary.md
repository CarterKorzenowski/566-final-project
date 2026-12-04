# Run codex-on-qwen7b-plan

Model `codex`, start `baseline`, pattern order: Chain of Responsibility, Strategy, Factory, Command.

Wall time 8.9 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Chain of Responsibility | `src/smolagents/local_python_executor.py::evaluate_ast` | 58 | yes (attempt 1) |
| 2 | Strategy | `src/smolagents/utils.py::instance_to_source` | 30 | yes (attempt 1) |
| 3 | Factory | `src/smolagents/remote_executors.py::DockerExecutor.__init__` | 18 | yes (attempt 2) |
| 4 | Command | `src/smolagents/agents.py::CodeAgent._step_stream` | 21 | yes (attempt 3) |

**Patterns applied and kept: 4** (Chain of Responsibility, Command, Factory, Strategy); steps kept: 4 of 4.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 418 | 445 |
| nloc | 6965 | 6896 |
| avg_ccn | 4.431 | 4.11 |
| max_ccn | 58 | 43 |
| fns_ccn_gt10 | 40 | 38 |
| fns_ccn_gt15 | 18 | 16 |
| avg_cognitive | 5.05 | 4.656 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 36 | 33 |
| avg_mi | 41.62 | 41.45 |
| duplication_pct | 0.35 | 0.35 |
| classes_lcom4_gt1 | 14 | 14 |
| avg_instability | 0.451 | 0.451 |
| pylint_smells_total | 119 | 111 |

## Full validation of the final code

Tests passing 900 (start 893), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
