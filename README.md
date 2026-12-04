# LLM refactoring pipeline with Codex (gpt-6-luna)

CIS 566 final project: *Analysis of LLM-Assisted Architectural Refactoring for Agentic Systems*.

This folder is the two-stage refactoring pipeline as run with **OpenAI's gpt-6-luna through the Codex CLI**, together
with the results of every Codex run. (The local Qwen 2.5-Coder 7B experiments are on the `llm-pipeline` branch; the
same pipeline also supports `--model ollama:qwen2.5-coder:7b`, used here only as the comparison.)

## What the pipeline does

The system under study is Hugging Face smolagents v1.26.0. The pipeline runs in two stages:

1. **Stage 1**: gpt-6-luna reads the 15 most complex functions and our ranking of four design patterns (Chain of
   Responsibility, Strategy, Factory, Command). It answers with a checklist of (pattern, function) pairs in JSON.
2. **Stage 2**: for each checklist item, gpt-6-luna rewrites the function with that pattern. The script splices the
   answer into the code and runs the **behavior gate**:
   - about 900 smolagents tests
   - 15 agent scenarios whose traces must be byte-identical
   - 12,741 recorded input/output cases
   - targeted tests

   A step is kept (committed) only if behavior is identical **and** the function got simpler. A failed step gets the
   gate's findings back as feedback, at most twice, and is then rolled back.

Every attempt is labeled REFACTORING, NO STRUCTURAL GAIN, NOT A REFACTORING or INVALID. `METRICS.md` defines every
metric and rule.

## Results with gpt-6-luna (14 runs in total, 10 with Codex)

| Run | Start | Kept |
|---|---|---|
| codex-baseline, -repeat, -reversed, -rep2 | original smolagents | 7 of 8 in every run |
| codex-baseline-round2 | Codex's own refactored code | 8 of 8 |
| codex-hand, -reversed, -rep2 | the team's hand-refactored code | 6/8, 6/8, 5/6 |
| codex-on-qwen7b-plan | Qwen 7B's checklist | 4 of 4 (Qwen itself kept 0) |
| codex-hand-runfix | `MultiStepAgent.run` after the parser fix | 1 of 1 |

Overall:

- 58 of 94 Codex attempts were accepted, and every final version passed the full validation.
- On the original code, average cyclomatic complexity fell by 7 to 14%. `evaluate_ast` went from CCN 58 to 4, and
  `SafeSerializer.to_json_safe` from 43 to 3.
- A later differential audit of the interpreter found one accepted step that changed behavior: in codex-baseline
  step 1, `[*a, 3]` now raises a RecursionError.

Results files:

- `results/report/RESULTS.md`: all tables for the 14 runs, including Qwen for comparison.
- `results/runs/<run>/summary.md`: one summary per run.
- `results/runs/<run>/step*/attempt*/`: each attempt's `prompt.md`, `response.md` (gpt-6-luna's answer),
  `diff.patch` and `metrics.json`, plus the gate's results in `gate/`.

I left out the large raw files (`recording.json`, `behavior.json`, about 600 MB): the summaries `recording.txt` and
`behavior.txt` are included instead. All 101 Codex calls of these runs were served by `gpt-6-luna`, according to the
Codex session logs. The runs used `--model codex`, the CLI's default, which was gpt-6-luna. `run_codex.sh` pins the
model explicitly.

## Requirements

- macOS or Linux, git, Python 3.10–3.12, about 3 GB of disk.
- The Codex CLI (we used v0.174.0, installed with `brew install --cask codex`), logged in once with `codex login`
  (a ChatGPT account; no API key needed).

## Setup (once)

```bash
bash setup.sh ~/cis566-final      # restores smolagents (branches baseline, hand, ...) and builds its .venv
```

## Running

All Codex runs, in sequence, then the report (about 2 hours in total, 12–14 minutes per run):

```bash
bash run_codex.sh ~/cis566-final/smolagents
```

A single run:

```bash
PY=~/cis566-final/smolagents/.venv/bin/python
$PY run_pipeline.py --repo ~/cis566-final/smolagents --start baseline --model codex:gpt-6-luna --name codex-baseline
$PY report.py
```

Useful options:

- `--start hand` starts from the hand-refactored code instead of the original.
- `--plan <plan.json>` reuses a checklist.
- `--order reversed` applies the patterns in reverse order.
- `--model codex` uses the Codex CLI's default model.

Never run two pipelines at the same time: they share the smolagents repo and its working tree. Each run leaves its
code on the branch `run/<name>`, with one tag per kept step (`<name>-stepNN`).

## Layout

```
run_pipeline.py      one run = one model, one starting version
run_codex.sh         every Codex run of the final phase, model pinned to gpt-6-luna
report.py            all runs -> report/RESULTS.md and CSV tables
check_branch.py      gate check of a whole branch against baseline
progress.py          progress bars of running runs
METRICS.md           metrics, gate and labels, defined
setup.sh             one-time setup
pipeline/
  llm.py             model back ends: Codex CLI (codex exec, read-only sandbox), Ollama, Gemini, replay
  stage1.py          target picking
  stage2.py          the pattern loop (includes the fix: code fences count only at the start of a line)
  gate.py            the behavior gate
  metrics.py         function metrics (CCN, cognitive complexity, lines)
  patterns.py        the four patterns, their ranking and prompt guides
  common.py, edits.py
tools/               behavior harness, characterization recording, structural metrics, targeted tests
codebase/            smolagents-final.bundle: the baseline and hand-refactored code (used by setup.sh)
plans/               checklists reused by run_codex.sh (Qwen 7B's checklist; MultiStepAgent.run only)
results/             report and per-run results of the Codex runs
```
