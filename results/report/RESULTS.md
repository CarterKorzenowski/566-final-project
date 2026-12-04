# Pipeline results

## Runs

| Run | Model | Start | Order | Targets | Steps kept | Patterns kept | Attempts | LLM calls kept/total | Tokens in | Tokens out | LLM min | Gate min | Final behavior preserved |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| codex-baseline | codex | baseline | ranked | 8 | 7 | 4 | 10 | 7/10 | 168335 | 12707 | 4.4 | 7.7 | True |
| codex-baseline-rep2 | codex | baseline | ranked | 8 | 7 | 4 | 10 | 7/10 | 159125 | 10801 | 3.8 | 7.7 | True |
| codex-baseline-repeat | codex | baseline | ranked | 8 | 7 | 4 | 10 | 7/10 | 163086 | 11879 | 4.1 | 6.4 | True |
| codex-baseline-reversed | codex | baseline | reversed | 8 | 7 | 4 | 11 | 7/11 | 182099 | 15205 | 5.1 | 7.9 | True |
| codex-baseline-round2 | codex | run/codex-baseline | ranked | 8 | 8 | 4 | 10 | 8/10 | 162647 | 11875 | 4.1 | 7.0 | True |
| codex-hand | codex | hand | ranked | 8 | 6 | 4 | 14 | 6/14 | 234991 | 14204 | 5.3 | 8.6 | True |
| codex-hand-rep2 | codex | hand | ranked | 6 | 5 | 3 | 9 | 5/9 | 146403 | 9217 | 3.2 | 7.0 | True |
| codex-hand-reversed | codex | hand | reversed | 8 | 6 | 4 | 12 | 6/12 | 198392 | 13342 | 4.7 | 7.1 | True |
| codex-hand-runfix | codex | hand | ranked | 1 | 1 | 1 | 1 | 1/1 | 16311 | 1276 | 0.4 | 0.8 | True |
| codex-on-qwen7b-plan | codex | baseline | ranked | 4 | 4 | 4 | 7 | 4/7 | 117543 | 8936 | 3.0 | 4.7 | True |
| qwen7b-baseline | ollama-qwen2.5-coder:7b | baseline | ranked | 4 | 0 | 0 | 12 | 0/12 | 41992 | 11028 | 8.3 | 2.4 | True |
| qwen7b-baseline-reversed | ollama-qwen2.5-coder:7b | baseline | reversed | 4 | 0 | 0 | 12 | 0/12 | 41992 | 11028 | 8.3 | 2.4 | True |
| qwen7b-codexplan-baseline | ollama-qwen2.5-coder:7b | baseline | ranked | 8 | 1 | 1 | 22 | 1/22 | 90749 | 27068 | 21.2 | 11.9 | True |
| qwen7b-hand | ollama-qwen2.5-coder:7b | hand | ranked | 4 | 0 | 0 | 12 | 0/12 | 42648 | 11015 | 8.4 | 4.5 | True |

## By pattern

Labels count attempts; a step can take up to three attempts.

| Model | Start | Pattern | Steps tried | Steps kept | Kept on 1st attempt | Attempts | REFACTORING | NO STRUCTURAL GAIN | NOT A REFACTORING | INVALID |
|---|---|---|---|---|---|---|---|---|---|---|
| codex | baseline | Chain of Responsibility | 9 | 9 | 9 | 9 | 9 | 0 | 0 | 0 |
| codex | baseline | Command | 9 | 9 | 8 | 11 | 9 | 1 | 0 | 1 |
| codex | baseline | Factory | 9 | 8 | 6 | 13 | 8 | 2 | 2 | 1 |
| codex | baseline | Strategy | 9 | 6 | 6 | 15 | 6 | 2 | 5 | 2 |
| codex | hand | Chain of Responsibility | 6 | 3 | 3 | 12 | 3 | 0 | 9 | 0 |
| codex | hand | Command | 4 | 4 | 4 | 4 | 4 | 0 | 0 | 0 |
| codex | hand | Factory | 6 | 6 | 6 | 6 | 6 | 0 | 0 | 0 |
| codex | hand | Strategy | 7 | 5 | 3 | 14 | 5 | 0 | 3 | 6 |
| codex | run/codex-baseline | Chain of Responsibility | 2 | 2 | 2 | 2 | 2 | 0 | 0 | 0 |
| codex | run/codex-baseline | Command | 2 | 2 | 2 | 2 | 2 | 0 | 0 | 0 |
| codex | run/codex-baseline | Factory | 2 | 2 | 2 | 2 | 2 | 0 | 0 | 0 |
| codex | run/codex-baseline | Strategy | 2 | 2 | 1 | 4 | 2 | 0 | 1 | 1 |
| ollama-qwen2.5-coder:7b | baseline | Chain of Responsibility | 4 | 0 | 0 | 12 | 0 | 0 | 5 | 7 |
| ollama-qwen2.5-coder:7b | baseline | Command | 4 | 0 | 0 | 12 | 0 | 6 | 6 | 0 |
| ollama-qwen2.5-coder:7b | baseline | Factory | 4 | 1 | 1 | 10 | 1 | 0 | 0 | 9 |
| ollama-qwen2.5-coder:7b | baseline | Strategy | 4 | 0 | 0 | 12 | 0 | 0 | 3 | 9 |
| ollama-qwen2.5-coder:7b | hand | Chain of Responsibility | 1 | 0 | 0 | 3 | 0 | 0 | 3 | 0 |
| ollama-qwen2.5-coder:7b | hand | Command | 1 | 0 | 0 | 3 | 0 | 0 | 0 | 3 |
| ollama-qwen2.5-coder:7b | hand | Factory | 1 | 0 | 0 | 3 | 0 | 2 | 1 | 0 |
| ollama-qwen2.5-coder:7b | hand | Strategy | 1 | 0 | 0 | 3 | 0 | 0 | 0 | 3 |

## Gate comparison

A tests-only gate accepts a candidate when no previously passing test fails. A false accept is a candidate it would have accepted although the full gate found a behavior change.

| Candidates that ran the gate | Passed the test suite | Behavior preserved (full gate) | Tests-only false accepts | Caught by scenarios | Caught by recording | Caught by targeted tests |
|---|---|---|---|---|---|---|
| 110 | 72 | 72 | 0 | 0 | 0 | 0 |

## Why attempts failed

| Failure type | Attempts |
|---|---|
| not a refactoring | 38 |
| invalid: undefined names | 25 |
| no structural gain | 13 |
| invalid: syntax error | 13 |
| invalid: signature changed | 4 |

## Kept steps: the target before and after

| Run | Pattern | Function | Attempt | CCN before | CCN after | Cognitive before | Cognitive after | Lines before | Lines after | New functions | Max CCN of new code |
|---|---|---|---|---|---|---|---|---|---|---|---|
| codex-baseline | Chain of Responsibility | evaluate_ast | 1 | 58 | 4 | 54 | 4 | 115 | 18 | 19 | 4 |
| codex-baseline | Chain of Responsibility | SafeSerializer.to_json_safe | 1 | 43 | 3 | 38 | 3 | 60 | 7 | 15 | 9 |
| codex-baseline | Strategy | _parse_type_hint | 1 | 19 | 4 | 16 | 4 | 47 | 8 | 8 | 5 |
| codex-baseline | Factory | Tool.validate_arguments | 1 | 25 | 21 | 32 | 25 | 70 | 59 | 3 | 5 |
| codex-baseline | Factory | DockerExecutor.__init__ | 1 | 18 | 7 | 19 | 6 | 83 | 71 | 3 | 7 |
| codex-baseline | Command | evaluate_import | 1 | 16 | 3 | 46 | 3 | 34 | 5 | 2 | 11 |
| codex-baseline | Command | agglomerate_stream_deltas | 1 | 17 | 6 | 49 | 4 | 54 | 41 | 3 | 11 |
| codex-baseline-rep2 | Chain of Responsibility | evaluate_ast | 1 | 58 | 4 | 54 | 4 | 115 | 18 | 9 | 57 |
| codex-baseline-rep2 | Chain of Responsibility | SafeSerializer.to_json_safe | 1 | 43 | 3 | 38 | 3 | 60 | 9 | 15 | 9 |
| codex-baseline-rep2 | Strategy | get_clean_message_list | 1 | 16 | 13 | 45 | 28 | 52 | 41 | 12 | 4 |
| codex-baseline-rep2 | Strategy | _parse_type_hint | 1 | 19 | 5 | 16 | 3 | 47 | 15 | 8 | 5 |
| codex-baseline-rep2 | Factory | DockerExecutor.__init__ | 1 | 18 | 5 | 19 | 4 | 83 | 42 | 1 | 14 |
| codex-baseline-rep2 | Command | evaluate_import | 1 | 16 | 3 | 46 | 3 | 34 | 5 | 2 | 11 |
| codex-baseline-rep2 | Command | agglomerate_stream_deltas | 1 | 17 | 6 | 49 | 4 | 54 | 32 | 4 | 11 |
| codex-baseline-repeat | Chain of Responsibility | evaluate_ast | 1 | 58 | 2 | 54 | 1 | 115 | 14 | 4 | 18 |
| codex-baseline-repeat | Chain of Responsibility | SafeSerializer.to_json_safe | 1 | 43 | 3 | 38 | 3 | 60 | 7 | 12 | 9 |
| codex-baseline-repeat | Strategy | _parse_type_hint | 1 | 19 | 4 | 16 | 4 | 47 | 10 | 7 | 5 |
| codex-baseline-repeat | Factory | Tool.validate_arguments | 1 | 25 | 21 | 32 | 25 | 70 | 59 | 3 | 3 |
| codex-baseline-repeat | Factory | DockerExecutor.__init__ | 1 | 18 | 12 | 19 | 9 | 83 | 74 | 4 | 4 |
| codex-baseline-repeat | Command | evaluate_import | 1 | 16 | 3 | 46 | 3 | 34 | 5 | 2 | 11 |
| codex-baseline-repeat | Command | agglomerate_stream_deltas | 1 | 17 | 6 | 49 | 4 | 54 | 41 | 3 | 11 |
| codex-baseline-reversed | Command | evaluate_import | 1 | 16 | 3 | 46 | 3 | 34 | 4 | 3 | 11 |
| codex-baseline-reversed | Command | agglomerate_stream_deltas | 1 | 17 | 6 | 49 | 4 | 54 | 32 | 3 | 11 |
| codex-baseline-reversed | Factory | Tool.validate_arguments | 2 | 25 | 21 | 32 | 25 | 70 | 57 | 3 | 3 |
| codex-baseline-reversed | Factory | DockerExecutor.__init__ | 1 | 18 | 4 | 19 | 3 | 83 | 40 | 1 | 15 |
| codex-baseline-reversed | Strategy | _parse_type_hint | 1 | 19 | 6 | 16 | 6 | 47 | 15 | 7 | 5 |
| codex-baseline-reversed | Chain of Responsibility | evaluate_ast | 1 | 58 | 2 | 54 | 1 | 115 | 13 | 46 | 4 |
| codex-baseline-reversed | Chain of Responsibility | SafeSerializer.to_json_safe | 1 | 43 | 3 | 38 | 3 | 60 | 9 | 15 | 9 |
| codex-baseline-round2 | Chain of Responsibility | evaluate_call | 1 | 34 | 26 | 43 | 34 | 87 | 63 | 5 | 6 |
| codex-baseline-round2 | Chain of Responsibility | get_clean_message_list | 1 | 16 | 11 | 45 | 26 | 52 | 28 | 3 | 7 |
| codex-baseline-round2 | Strategy | CodeAgent._step_stream | 3 | 21 | 20 | 28 | 26 | 108 | 94 | 3 | 2 |
| codex-baseline-round2 | Strategy | evaluate_augassign | 1 | 15 | 2 | 24 | 8 | 50 | 23 | 4 | 12 |
| codex-baseline-round2 | Factory | tool | 1 | 16 | 3 | 16 | 4 | 74 | 11 | 1 | 14 |
| codex-baseline-round2 | Factory | instance_to_source | 1 | 30 | 24 | 26 | 21 | 63 | 48 | 0 | 0 |
| codex-baseline-round2 | Command | evaluate_class_def | 1 | 24 | 11 | 35 | 11 | 64 | 37 | 5 | 8 |
| codex-baseline-round2 | Command | evaluate_condition | 1 | 15 | 6 | 18 | 8 | 39 | 21 | 11 | 1 |
| codex-hand | Chain of Responsibility | _parse_type_hint | 1 | 19 | 3 | 16 | 3 | 47 | 8 | 7 | 6 |
| codex-hand | Strategy | get_clean_message_list | 3 | 16 | 8 | 45 | 13 | 52 | 32 | 14 | 4 |
| codex-hand | Factory | tool | 1 | 16 | 3 | 16 | 4 | 74 | 11 | 2 | 14 |
| codex-hand | Factory | DockerExecutor.__init__ | 1 | 18 | 6 | 19 | 5 | 83 | 58 | 3 | 7 |
| codex-hand | Command | evaluate_import | 1 | 16 | 3 | 46 | 3 | 34 | 4 | 2 | 11 |
| codex-hand | Command | evaluate_class_def | 1 | 24 | 11 | 35 | 11 | 64 | 35 | 5 | 8 |
| codex-hand-rep2 | Chain of Responsibility | evaluate_call | 1 | 34 | 23 | 43 | 31 | 87 | 60 | 7 | 6 |
| codex-hand-rep2 | Strategy | _parse_type_hint | 1 | 19 | 6 | 16 | 6 | 47 | 15 | 7 | 5 |
| codex-hand-rep2 | Strategy | get_clean_message_list | 2 | 16 | 10 | 45 | 16 | 52 | 37 | 12 | 4 |
| codex-hand-rep2 | Factory | tool | 1 | 16 | 3 | 16 | 4 | 74 | 10 | 2 | 14 |
| codex-hand-rep2 | Factory | DockerExecutor.__init__ | 1 | 18 | 7 | 19 | 6 | 83 | 61 | 2 | 7 |
| codex-hand-reversed | Command | evaluate_import | 1 | 16 | 2 | 46 | 1 | 34 | 5 | 3 | 11 |
| codex-hand-reversed | Command | evaluate_class_def | 1 | 24 | 7 | 35 | 8 | 64 | 27 | 11 | 7 |
| codex-hand-reversed | Factory | tool | 1 | 16 | 3 | 16 | 4 | 74 | 13 | 2 | 14 |
| codex-hand-reversed | Factory | DockerExecutor.__init__ | 1 | 18 | 13 | 19 | 10 | 83 | 70 | 4 | 3 |
| codex-hand-reversed | Strategy | get_clean_message_list | 1 | 16 | 14 | 45 | 33 | 52 | 45 | 12 | 4 |
| codex-hand-reversed | Chain of Responsibility | _parse_type_hint | 1 | 19 | 3 | 16 | 3 | 47 | 8 | 7 | 6 |
| codex-hand-runfix | Strategy | MultiStepAgent.run | 1 | 16 | 8 | 26 | 7 | 68 | 40 | 3 | 9 |
| codex-on-qwen7b-plan | Chain of Responsibility | evaluate_ast | 1 | 58 | 2 | 54 | 1 | 115 | 14 | 21 | 4 |
| codex-on-qwen7b-plan | Strategy | instance_to_source | 1 | 30 | 22 | 26 | 14 | 63 | 45 | 2 | 5 |
| codex-on-qwen7b-plan | Factory | DockerExecutor.__init__ | 2 | 18 | 16 | 19 | 19 | 83 | 83 | 0 | 0 |
| codex-on-qwen7b-plan | Command | CodeAgent._step_stream | 3 | 21 | 1 | 28 | 0 | 108 | 6 | 4 | 10 |
| qwen7b-codexplan-baseline | Factory | DockerExecutor.__init__ | 1 | 18 | 3 | 19 | 2 | 83 | 41 | 1 | 15 |

## Package metrics, start against final

| Run | Metric | Start | Final | Change |
|---|---|---|---|---|
| codex-baseline | functions | 418 | 471 | 53 |
| codex-baseline | nloc | 6965 | 7059 | 94 |
| codex-baseline | avg_ccn | 4.431 | 3.953 | -0.478 |
| codex-baseline | max_ccn | 58 | 34 | -24 |
| codex-baseline | fns_ccn_gt10 | 40 | 36 | -4 |
| codex-baseline | fns_ccn_gt15 | 18 | 12 | -6 |
| codex-baseline | avg_cognitive | 5.05 | 4.338 | -0.712 |
| codex-baseline | fns_cognitive_gt15 | 36 | 32 | -4 |
| codex-baseline | avg_mi | 41.62 | 41.17 | -0.45 |
| codex-baseline | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-baseline | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-baseline | classes_lcom4_gt1 | 14 | 14 | 0 |
| codex-baseline | pylint_smells_total | 119 | 107 | -12 |
| codex-baseline-rep2 | functions | 418 | 469 | 51 |
| codex-baseline-rep2 | nloc | 6965 | 7130 | 165 |
| codex-baseline-rep2 | avg_ccn | 4.431 | 4.134 | -0.297 |
| codex-baseline-rep2 | max_ccn | 58 | 57 | -1 |
| codex-baseline-rep2 | fns_ccn_gt10 | 40 | 39 | -1 |
| codex-baseline-rep2 | fns_ccn_gt15 | 18 | 13 | -5 |
| codex-baseline-rep2 | avg_cognitive | 5.05 | 4.531 | -0.519 |
| codex-baseline-rep2 | fns_cognitive_gt15 | 36 | 34 | -2 |
| codex-baseline-rep2 | avg_mi | 41.62 | 41.07 | -0.55 |
| codex-baseline-rep2 | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-baseline-rep2 | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-baseline-rep2 | classes_lcom4_gt1 | 14 | 18 | 4 |
| codex-baseline-rep2 | pylint_smells_total | 119 | 112 | -7 |
| codex-baseline-repeat | functions | 418 | 453 | 35 |
| codex-baseline-repeat | nloc | 6965 | 7041 | 76 |
| codex-baseline-repeat | avg_ccn | 4.431 | 4.073 | -0.358 |
| codex-baseline-repeat | max_ccn | 58 | 34 | -24 |
| codex-baseline-repeat | fns_ccn_gt10 | 40 | 38 | -2 |
| codex-baseline-repeat | fns_ccn_gt15 | 18 | 13 | -5 |
| codex-baseline-repeat | avg_cognitive | 5.05 | 4.51 | -0.54 |
| codex-baseline-repeat | fns_cognitive_gt15 | 36 | 32 | -4 |
| codex-baseline-repeat | avg_mi | 41.62 | 41.23 | -0.39 |
| codex-baseline-repeat | duplication_pct | 0.35 | 0.35 | 0.0 |
| codex-baseline-repeat | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-baseline-repeat | classes_lcom4_gt1 | 14 | 14 | 0 |
| codex-baseline-repeat | pylint_smells_total | 119 | 110 | -9 |
| codex-baseline-reversed | functions | 418 | 496 | 78 |
| codex-baseline-reversed | nloc | 6965 | 7048 | 83 |
| codex-baseline-reversed | avg_ccn | 4.431 | 3.804 | -0.627 |
| codex-baseline-reversed | max_ccn | 58 | 34 | -24 |
| codex-baseline-reversed | fns_ccn_gt10 | 40 | 37 | -3 |
| codex-baseline-reversed | fns_ccn_gt15 | 18 | 12 | -6 |
| codex-baseline-reversed | avg_cognitive | 5.05 | 4.125 | -0.925 |
| codex-baseline-reversed | fns_cognitive_gt15 | 36 | 33 | -3 |
| codex-baseline-reversed | avg_mi | 41.62 | 41.17 | -0.45 |
| codex-baseline-reversed | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-baseline-reversed | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-baseline-reversed | classes_lcom4_gt1 | 14 | 14 | 0 |
| codex-baseline-reversed | pylint_smells_total | 119 | 107 | -12 |
| codex-baseline-round2 | functions | 471 | 503 | 32 |
| codex-baseline-round2 | nloc | 7059 | 7129 | 70 |
| codex-baseline-round2 | avg_ccn | 3.953 | 3.746 | -0.207 |
| codex-baseline-round2 | max_ccn | 34 | 28 | -6 |
| codex-baseline-round2 | fns_ccn_gt10 | 36 | 35 | -1 |
| codex-baseline-round2 | fns_ccn_gt15 | 12 | 9 | -3 |
| codex-baseline-round2 | avg_cognitive | 4.338 | 4.006 | -0.332 |
| codex-baseline-round2 | fns_cognitive_gt15 | 32 | 28 | -4 |
| codex-baseline-round2 | avg_mi | 41.17 | 41.02 | -0.15 |
| codex-baseline-round2 | duplication_pct | 0.34 | 0.34 | 0.0 |
| codex-baseline-round2 | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-baseline-round2 | classes_lcom4_gt1 | 14 | 14 | 0 |
| codex-baseline-round2 | pylint_smells_total | 107 | 121 | 14 |
| codex-hand | functions | 473 | 506 | 33 |
| codex-hand | nloc | 7006 | 7076 | 70 |
| codex-hand | avg_ccn | 3.941 | 3.749 | -0.192 |
| codex-hand | max_ccn | 34 | 34 | 0 |
| codex-hand | fns_ccn_gt10 | 38 | 35 | -3 |
| codex-hand | fns_ccn_gt15 | 15 | 9 | -6 |
| codex-hand | avg_cognitive | 4.355 | 3.998 | -0.357 |
| codex-hand | fns_cognitive_gt15 | 34 | 29 | -5 |
| codex-hand | avg_mi | 45.2 | 44.96 | -0.24 |
| codex-hand | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-hand | avg_instability | 0.469 | 0.469 | 0.0 |
| codex-hand | classes_lcom4_gt1 | 17 | 21 | 4 |
| codex-hand | pylint_smells_total | 115 | 118 | 3 |
| codex-hand-rep2 | functions | 473 | 503 | 30 |
| codex-hand-rep2 | nloc | 7006 | 7091 | 85 |
| codex-hand-rep2 | avg_ccn | 3.941 | 3.777 | -0.164 |
| codex-hand-rep2 | max_ccn | 34 | 30 | -4 |
| codex-hand-rep2 | fns_ccn_gt10 | 38 | 35 | -3 |
| codex-hand-rep2 | fns_ccn_gt15 | 15 | 11 | -4 |
| codex-hand-rep2 | avg_cognitive | 4.355 | 4.087 | -0.268 |
| codex-hand-rep2 | fns_cognitive_gt15 | 34 | 31 | -3 |
| codex-hand-rep2 | avg_mi | 45.2 | 44.94 | -0.26 |
| codex-hand-rep2 | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-hand-rep2 | avg_instability | 0.469 | 0.469 | 0.0 |
| codex-hand-rep2 | classes_lcom4_gt1 | 17 | 21 | 4 |
| codex-hand-rep2 | pylint_smells_total | 115 | 111 | -4 |
| codex-hand-reversed | functions | 473 | 512 | 39 |
| codex-hand-reversed | nloc | 7006 | 7105 | 99 |
| codex-hand-reversed | avg_ccn | 3.941 | 3.725 | -0.216 |
| codex-hand-reversed | max_ccn | 34 | 34 | 0 |
| codex-hand-reversed | fns_ccn_gt10 | 38 | 36 | -2 |
| codex-hand-reversed | fns_ccn_gt15 | 15 | 9 | -6 |
| codex-hand-reversed | avg_cognitive | 4.355 | 3.969 | -0.386 |
| codex-hand-reversed | fns_cognitive_gt15 | 34 | 30 | -4 |
| codex-hand-reversed | avg_mi | 45.2 | 44.92 | -0.28 |
| codex-hand-reversed | duplication_pct | 0.35 | 0.34 | -0.01 |
| codex-hand-reversed | avg_instability | 0.469 | 0.469 | 0.0 |
| codex-hand-reversed | classes_lcom4_gt1 | 17 | 21 | 4 |
| codex-hand-reversed | pylint_smells_total | 115 | 128 | 13 |
| codex-hand-runfix | functions | 473 | 476 | 3 |
| codex-hand-runfix | nloc | 7006 | 7038 | 32 |
| codex-hand-runfix | avg_ccn | 3.941 | 3.922 | -0.019 |
| codex-hand-runfix | max_ccn | 34 | 34 | 0 |
| codex-hand-runfix | fns_ccn_gt10 | 38 | 37 | -1 |
| codex-hand-runfix | fns_ccn_gt15 | 15 | 14 | -1 |
| codex-hand-runfix | avg_cognitive | 4.355 | 4.328 | -0.027 |
| codex-hand-runfix | fns_cognitive_gt15 | 34 | 34 | 0 |
| codex-hand-runfix | avg_mi | 45.2 | 45.17 | -0.03 |
| codex-hand-runfix | duplication_pct | 0.35 | 0.35 | 0.0 |
| codex-hand-runfix | avg_instability | 0.469 | 0.469 | 0.0 |
| codex-hand-runfix | classes_lcom4_gt1 | 17 | 17 | 0 |
| codex-hand-runfix | pylint_smells_total | 115 | 114 | -1 |
| codex-on-qwen7b-plan | functions | 418 | 445 | 27 |
| codex-on-qwen7b-plan | nloc | 6965 | 6896 | -69 |
| codex-on-qwen7b-plan | avg_ccn | 4.431 | 4.11 | -0.321 |
| codex-on-qwen7b-plan | max_ccn | 58 | 43 | -15 |
| codex-on-qwen7b-plan | fns_ccn_gt10 | 40 | 38 | -2 |
| codex-on-qwen7b-plan | fns_ccn_gt15 | 18 | 16 | -2 |
| codex-on-qwen7b-plan | avg_cognitive | 5.05 | 4.656 | -0.394 |
| codex-on-qwen7b-plan | fns_cognitive_gt15 | 36 | 33 | -3 |
| codex-on-qwen7b-plan | avg_mi | 41.62 | 41.45 | -0.17 |
| codex-on-qwen7b-plan | duplication_pct | 0.35 | 0.35 | 0.0 |
| codex-on-qwen7b-plan | avg_instability | 0.451 | 0.451 | 0.0 |
| codex-on-qwen7b-plan | classes_lcom4_gt1 | 14 | 14 | 0 |
| codex-on-qwen7b-plan | pylint_smells_total | 119 | 111 | -8 |
| qwen7b-baseline | functions | 418 | 418 | 0 |
| qwen7b-baseline | nloc | 6965 | 6965 | 0 |
| qwen7b-baseline | avg_ccn | 4.431 | 4.431 | 0.0 |
| qwen7b-baseline | max_ccn | 58 | 58 | 0 |
| qwen7b-baseline | fns_ccn_gt10 | 40 | 40 | 0 |
| qwen7b-baseline | fns_ccn_gt15 | 18 | 18 | 0 |
| qwen7b-baseline | avg_cognitive | 5.05 | 5.05 | 0.0 |
| qwen7b-baseline | fns_cognitive_gt15 | 36 | 36 | 0 |
| qwen7b-baseline | avg_mi | 41.62 | 41.62 | 0.0 |
| qwen7b-baseline | duplication_pct | 0.35 | 0.35 | 0.0 |
| qwen7b-baseline | avg_instability | 0.451 | 0.451 | 0.0 |
| qwen7b-baseline | classes_lcom4_gt1 | 14 | 14 | 0 |
| qwen7b-baseline | pylint_smells_total | 119 | 119 | 0 |
| qwen7b-baseline-reversed | functions | 418 | 418 | 0 |
| qwen7b-baseline-reversed | nloc | 6965 | 6965 | 0 |
| qwen7b-baseline-reversed | avg_ccn | 4.431 | 4.431 | 0.0 |
| qwen7b-baseline-reversed | max_ccn | 58 | 58 | 0 |
| qwen7b-baseline-reversed | fns_ccn_gt10 | 40 | 40 | 0 |
| qwen7b-baseline-reversed | fns_ccn_gt15 | 18 | 18 | 0 |
| qwen7b-baseline-reversed | avg_cognitive | 5.05 | 5.05 | 0.0 |
| qwen7b-baseline-reversed | fns_cognitive_gt15 | 36 | 36 | 0 |
| qwen7b-baseline-reversed | avg_mi | 41.62 | 41.62 | 0.0 |
| qwen7b-baseline-reversed | duplication_pct | 0.35 | 0.35 | 0.0 |
| qwen7b-baseline-reversed | avg_instability | 0.451 | 0.451 | 0.0 |
| qwen7b-baseline-reversed | classes_lcom4_gt1 | 14 | 14 | 0 |
| qwen7b-baseline-reversed | pylint_smells_total | 119 | 119 | 0 |
| qwen7b-codexplan-baseline | functions | 418 | 419 | 1 |
| qwen7b-codexplan-baseline | nloc | 6965 | 6960 | -5 |
| qwen7b-codexplan-baseline | avg_ccn | 4.431 | 4.42 | -0.011 |
| qwen7b-codexplan-baseline | max_ccn | 58 | 58 | 0 |
| qwen7b-codexplan-baseline | fns_ccn_gt10 | 40 | 40 | 0 |
| qwen7b-codexplan-baseline | fns_ccn_gt15 | 18 | 17 | -1 |
| qwen7b-codexplan-baseline | avg_cognitive | 5.05 | 5.036 | -0.014 |
| qwen7b-codexplan-baseline | fns_cognitive_gt15 | 36 | 36 | 0 |
| qwen7b-codexplan-baseline | avg_mi | 41.62 | 41.62 | 0.0 |
| qwen7b-codexplan-baseline | duplication_pct | 0.35 | 0.35 | 0.0 |
| qwen7b-codexplan-baseline | avg_instability | 0.451 | 0.451 | 0.0 |
| qwen7b-codexplan-baseline | classes_lcom4_gt1 | 14 | 14 | 0 |
| qwen7b-codexplan-baseline | pylint_smells_total | 119 | 117 | -2 |
| qwen7b-hand | functions | 473 | 473 | 0 |
| qwen7b-hand | nloc | 7006 | 7006 | 0 |
| qwen7b-hand | avg_ccn | 3.941 | 3.941 | 0.0 |
| qwen7b-hand | max_ccn | 34 | 34 | 0 |
| qwen7b-hand | fns_ccn_gt10 | 38 | 38 | 0 |
| qwen7b-hand | fns_ccn_gt15 | 15 | 15 | 0 |
| qwen7b-hand | avg_cognitive | 4.355 | 4.355 | 0.0 |
| qwen7b-hand | fns_cognitive_gt15 | 34 | 34 | 0 |
| qwen7b-hand | avg_mi | 45.2 | 45.2 | 0.0 |
| qwen7b-hand | duplication_pct | 0.35 | 0.35 | 0.0 |
| qwen7b-hand | avg_instability | 0.469 | 0.469 | 0.0 |
| qwen7b-hand | classes_lcom4_gt1 | 17 | 17 | 0 |
| qwen7b-hand | pylint_smells_total | 115 | 115 | 0 |

