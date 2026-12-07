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

- 58 of 94 Codex attempts were accepted, and every final version passed our behavior gate. That is strong evidence,
  but not proof, that behavior is unchanged.
- On the original code, average cyclomatic complexity fell by 7 to 14%. `evaluate_ast` went from CCN 58 to 4, and
  `SafeSerializer.to_json_safe` from 43 to 3.
- Differential audits after the runs found that 8 of the 59 kept steps (58 by Codex, 1 by Qwen) change behavior on
  valid inputs the gate does not cover: 7 by Codex and 1 by Qwen. For example, after codex-baseline step 1, `[*a, 3]`
  raises a RecursionError in the sandbox interpreter. The final report lists all of them.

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

- **OS**: macOS or Linux. On Windows, use WSL (Ubuntu): the scripts are bash scripts.
- **Tools**: git and bash.
- **Python**: 3.10, 3.11 or 3.12. Newer versions such as 3.13 or 3.14 may fail to install some dependencies. Check
  with `python3.12 --version`; if needed, install one (for example `brew install python@3.12` or
  `sudo apt install python3.12-venv`).
- **Disk**: about 2 GB. The Python environment is 1.4 GB.
- **Network**: access to PyPI during setup, and to OpenAI while the pipeline runs.
- **Codex CLI**: we used v0.174.0.
  - Install it with `brew install --cask codex` or `npm install -g @openai/codex`.
  - Log in once with `codex login`, using a ChatGPT account whose plan includes the model `gpt-6-luna`. No API key
    is needed.
  - Check it works:

    ```bash
    codex exec --skip-git-repo-check --sandbox read-only -m gpt-6-luna "Reply with OK"
    ```

    It must answer `OK`.
- **Not needed**: Ollama or Docker. Tests that need Docker, the Hugging Face Hub or the internet are compared with
  the same tests on the starting version, so failing them the same way is fine.

## Quick start: just smolagents

The smolagents source is in `smolagents/`, so you don't need `setup.sh` to read or use it. Python still has to install
its dependencies once. From inside this folder:

```bash
python3.12 -m venv .venv                          # or python3.11 / python3.10
.venv/bin/pip install -e "./smolagents[toolkit]"
.venv/bin/python -c "import smolagents; print(smolagents.__version__)"      # prints 1.27.0.dev0
```

This is v1.26.0: at the upstream commit we pinned, `96f33fa`, the code in `src/` is identical to the v1.26.0 release
except for this version string.

## Running the pipeline

All 10 Codex runs, in sequence, then the report:

```bash
bash run_codex.sh
```

You don't need to run `setup.sh` yourself. The first time, `run_codex.sh` calls it to create `~/cis566-codex`, which
takes a minute or more depending on your connection. The pipeline needs this separate copy of smolagents, not the
`smolagents/` folder here, because it commits, rolls back and switches between the git branches `baseline` (the
original) and `hand` (the team's refactorings).

To do the setup by hand, or in another place, give `setup.sh` a **new** folder outside this Git repository. If the
folder already contains a `smolagents` checkout, `setup.sh` resets that checkout's `baseline` and `hand` branches.

```bash
bash setup.sh ~/my-folder python3.12
bash run_codex.sh ~/my-folder/smolagents
```

What to expect:

- **Time**: about 2 to 2.5 hours in total.
  - The first run on each starting version computes the reference checks once (about 5 minutes).
  - After that, a run takes 12–14 minutes; the gate takes most of the time, not the model.
- **Codex usage**: about 100 calls. Our runs used about 1.5 million input tokens and 120,000 output tokens in total.
- **Order**: the runs depend on each other in the order of the script.
  - The reversed and repeat runs reuse `runs/codex-baseline/stage1/plan.json` and `runs/codex-hand/stage1/plan.json`.
  - `codex-baseline-round2` starts from the branch `run/codex-baseline` that the first run creates.
  - `codex-on-qwen7b-plan` and `codex-hand-runfix` read their checklists from `plans/`.
  - Run the whole script, or the runs in the same order.
- **Restarting**: if it stops (for example at a Codex usage limit), run the same command again. Finished runs are
  skipped. A `WARNING ... llm_error.txt` line means Codex itself failed in that run: delete `runs/<name>` and run the
  script again.
- **Results**: they will not be identical to ours, because the model's answers vary. The overall picture (most
  targets kept, every final version passing the gate) should be similar. Our results are in `results/`.

Watch the progress from a second terminal:

```bash
~/cis566-codex/smolagents/.venv/bin/python progress.py
```

A quick check that everything works (one Codex call, about 6 minutes including the reference checks):

```bash
# after the setup (bash setup.sh ~/cis566-codex, or a first start of run_codex.sh)
PY=~/cis566-codex/smolagents/.venv/bin/python
$PY run_pipeline.py --repo ~/cis566-codex/smolagents --start baseline --model codex:gpt-6-luna --name smoke --stage1-only
```

A single full run, then the report:

```bash
$PY run_pipeline.py --repo ~/cis566-codex/smolagents --start baseline --model codex:gpt-6-luna --name codex-baseline
$PY report.py
```

## Looking at our refactored code

`results/codex-runs.bundle` holds the code Codex produced in our 10 runs: one branch `run/<name>` per run, and one tag
`<name>-stepNN` per kept step. To browse it:

```bash
git clone results/codex-runs.bundle codex-runs && cd codex-runs   # "remote HEAD ... unable to checkout" is expected
git branch -a
git log --oneline origin/run/codex-baseline     # one commit per kept step
git diff codex-baseline-step01~1 codex-baseline-step01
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
setup.sh             one-time setup (run_codex.sh calls it when needed)
smolagents/          smolagents source, upstream commit 96f33fa (the baseline), to read or install directly
pipeline/
  llm.py             model back ends: Codex CLI (codex exec, read-only sandbox), Ollama, Gemini, replay
  stage1.py          target picking
  stage2.py          the pattern loop (includes the fix: code fences count only at the start of a line)
  gate.py            the behavior gate
  metrics.py         function metrics (CCN, cognitive complexity, lines)
  patterns.py        the four patterns, their ranking and prompt guides
  common.py, edits.py
tools/               behavior harness, characterization recording, structural metrics, targeted tests
codebase/            smolagents-final.bundle: baseline (v1.26.0) and hand (team refactorings incl. Strategy), used by setup.sh
plans/               checklists reused by run_codex.sh (Qwen 7B's checklist; MultiStepAgent.run only)
results/             report and per-run results of the Codex runs; codex-runs.bundle = Codex's refactored code
```

## Credits

smolagents is by Hugging Face (https://github.com/huggingface/smolagents) and is licensed under Apache-2.0; see
`smolagents/LICENSE`. The copy here is commit `96f33fa` without one test image (`tests/data/000000039769.png`).
