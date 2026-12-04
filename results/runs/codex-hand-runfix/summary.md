# Run codex-hand-runfix

Model `codex`, start `hand`, pattern order: Chain of Responsibility, Strategy, Factory, Command.

Wall time 2.4 min.

## Stage 1 checklist

| # | Pattern | Function | CCN | Kept |
|---|---|---|---|---|
| 1 | Strategy | `src/smolagents/agents.py::MultiStepAgent.run` | 16 | yes (attempt 1) |

**Patterns applied and kept: 1** (Strategy); steps kept: 1 of 1.

## Final code against the start

| Metric | Start | Final |
|---|---|---|
| functions | 473 | 476 |
| nloc | 7006 | 7038 |
| avg_ccn | 3.941 | 3.922 |
| max_ccn | 34 | 34 |
| fns_ccn_gt10 | 38 | 37 |
| fns_ccn_gt15 | 15 | 14 |
| avg_cognitive | 4.355 | 4.328 |
| max_cognitive | 65 | 65 |
| fns_cognitive_gt15 | 34 | 34 |
| avg_mi | 45.2 | 45.17 |
| duplication_pct | 0.35 | 0.35 |
| classes_lcom4_gt1 | 17 | 17 |
| avg_instability | 0.469 | 0.469 |
| pylint_smells_total | 115 | 114 |

## Full validation of the final code

Tests passing 934 (start 927), regressions 0; scenarios identical 15/15; recording differences 0 of 12741; targeted regressions 0. Behavior preserved: **True**.
