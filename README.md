# Live demo: original vs refactored smolagents

This demo compares smolagents before and after an LLM refactored it. It shows that the refactored version still works, and
one bug that the tests did not catch.

There are two demos:

| Command | What it does | What you need |
|---|---|---|
| `bash demo.sh` | Main demo: complexity, the same agent task on both versions, live tests, and the bug. No LLM runs. | Python |
| `bash demo_llm.sh qwen` | The agent task with a real LLM on your laptop | Python and Ollama |
| `bash demo_llm.sh codex` | The agent task with a real LLM through your ChatGPT account | Python and the Codex CLI |

## Setup (once)

You need Git, internet, about 1 GB of free disk space, and **Python 3.11 or 3.12**. Other versions are not tested.

### Step 1: open a terminal and install Python

**Mac:** open Terminal. With [Homebrew](https://brew.sh):

```bash
brew install python@3.12
```

**Linux (Ubuntu 24.04):**

```bash
sudo apt update && sudo apt install -y git curl python3.12 python3.12-venv
```

**Windows:** the scripts do not run in PowerShell or Command Prompt. Open PowerShell as administrator, run
`wsl --install -d Ubuntu-24.04`, restart if it asks, and open the Ubuntu app. Then run the Linux command above and do all
the other steps in that Ubuntu window too.

Check the version. It must print `Python 3.12` and a number:

```bash
python3.12 --version
```

If you already have Python 3.11, you can use `python3.11` instead of `python3.12` in step 3.

### Step 2: download the demo

```bash
git clone -b demo --single-branch https://github.com/CarterKorzenowski/566-final-project.git cis566-demo
```

```bash
cd cis566-demo
```

If you already have this folder, just `cd` into it. Run all the commands below from the folder that contains `demo.sh`.

### Step 3: install the Python packages

```bash
python3.12 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

The scripts find `.venv` by themselves, so you do not have to activate it. You do not have to install smolagents: both
versions are in this folder.

## Demo 1: the main demo

```bash
bash demo.sh
```

It takes about 1 minute plus talking. Press Enter to go on after parts 1, 2 and 3.

| Part | What you should see |
|---|---|
| 1. Structure | Complexity of `evaluate_ast` goes from 58 to 4, and `to_json_safe` from 43 to 3 |
| 2. Behavior | The same agent task on both versions, then `IDENTICAL output` |
| 3. Tests | `452 passed` on both versions |
| 4. What the tests missed | `[*a, 3]` gives `[[1, 2], 3]` on the original and a `RecursionError` on the refactored version. **This error is expected.** Plain Python gives `[1, 2, 3]`, so the original is not right either. |

Other ways to run it:

| Command | What it does |
|---|---|
| `bash demo.sh old` | Part 2 on the original version only |
| `bash demo.sh new` | Part 2 on the refactored version only (use two windows to show them side by side) |
| `AUTO=1 bash demo.sh` | Everything without pauses |
| `bash demo.sh full` | The whole test suite on both versions, about 4 minutes |

`full` needs more packages (about 700 MB more). Install them first:

```bash
.venv/bin/python -m pip install -r requirements-full.txt
```

On our Mac, `full` gives 893 passed, 31 failed and 3 errors on both versions. Your numbers can differ, because some tests
need Docker or internet. What matters is the last line: the same tests should fail on both versions.

## Demo 2: a real LLM

The LLM writes the code that the agent runs. The question is which city is the warmest. The temperatures are fixed
(Dearborn 14, Detroit 11, Ann Arbor 9), so the right answer is always Dearborn. Do the setup above first, then choose Qwen
or Codex. You do not need both.

### Option A: Qwen 7B (free, runs on your laptop)

You need about 5 GB of disk space for the model. We suggest at least 8 GB of memory.

1. Install Ollama. On a Mac, download it from [ollama.com/download](https://ollama.com/download) and open it. On Linux or
   in the Ubuntu window on Windows, follow the Linux instructions on the same page.
2. Download the model (4.7 GB, once):

   ```bash
   ollama pull qwen2.5-coder:7b
   ```

   If it cannot connect, run `ollama serve` in a second terminal window and leave that window open.
3. Run it on both versions:

   ```bash
   bash demo_llm.sh qwen
   ```

After the download it works without internet. The first run is slower because the model has to load, so run it once
before you present.

### Option B: Codex (gpt-6-luna)

You need internet and a ChatGPT account whose plan includes Codex and the model `gpt-6-luna`. Each run uses a little of
your plan's limit.

1. Install the Codex CLI. On a Mac:

   ```bash
   brew install --cask codex
   ```

   On Linux or in the Ubuntu window on Windows, install [Node.js](https://nodejs.org) there and then run:

   ```bash
   npm install -g @openai/codex
   ```

2. Log in with your own account:

   ```bash
   codex login
   ```

3. Run it on both versions:

   ```bash
   bash demo_llm.sh codex
   ```

### One version only

Add `old` (original) or `new` (refactored) at the end, for example `bash demo_llm.sh qwen old` or
`bash demo_llm.sh codex new`.

### What to expect

- Each version should end with `Final answer: Dearborn` and `Check: CORRECT`.
- **Time:** about 10 seconds per version on our Mac. Qwen can take much longer on a laptop without a fast graphics chip.
- **Qwen:** on our Mac it gave the same code and answer in all 12 test runs, because the script uses fixed settings. On
  another computer the code can be a little different.
- **Codex:** its code can change from run to run. Compare only the final answer. It was correct in all our test runs.
- It is one easy task. It shows that a real LLM can use both versions, not that they always behave the same.
- If the LLM makes a mistake, run it again or go back to `bash demo.sh`.

## If something goes wrong

| Message | What to do |
|---|---|
| `python3.12: command not found` | Do step 1 again, then open a new terminal window |
| `ensurepip is not available` (Linux) | `sudo apt install python3.12-venv`, then do step 3 again |
| `The Python environment is missing` | Do step 3 in the folder that contains `demo.sh` |
| `No module named ...` | Run the `pip install` command from step 3 again. For `demo.sh full`, use `requirements-full.txt` |
| `demo.sh: No such file or directory` | You are in another folder. `cd` into the demo folder first |
| `Qwen is not ready` | Start Ollama (open the app or run `ollama serve`) and check that `ollama list` shows `qwen2.5-coder:7b` |
| `The Codex CLI is not installed` or `Log in first` | Do steps 1 and 2 of option B |
| `codex gave no answer` | Check your internet, your plan's limit, and that your plan includes `gpt-6-luna` |

If you move or rename the folder and the scripts stop working, delete `.venv` and do step 3 again.

**Tested on:** a Mac with Apple silicon, from a fresh download, with Python 3.12. We have not run it on Linux, Windows or
an Intel Mac. We only checked that the packages for demo 1 and demo 2 exist for 64-bit Intel/AMD Linux and Intel Macs.

## What is in this folder

| Folder or file | What it is |
|---|---|
| `original/` | smolagents as Hugging Face published it (commit `96f33fa`; one test image is left out) |
| `refactored/` | The same code after our pipeline run `codex-baseline`, which kept 7 refactoring steps |
| `demo.sh`, `demo_llm.sh` | The two demo scripts |
| `agent_demo.py`, `agent_llm.py`, `bug_demo.py` | The small programs that the scripts run |
| `requirements.txt` | The Python packages for both demos |
| `requirements-full.txt` | Extra packages, only for `bash demo.sh full` |

## Which LLM did what?

- **The refactoring:** gpt-6-luna, through the Codex CLI, wrote the code in `refactored/` before the demo, on 2026-12-04. A
  pipeline run takes about 12 to 15 minutes, so we do not run it live.
- **Demo 1:** no LLM. The agent's replies are scripted, so both versions get exactly the same input.
- **Demo 2:** Qwen2.5-Coder 7B or gpt-6-luna answers the weather question. It does not refactor anything.
