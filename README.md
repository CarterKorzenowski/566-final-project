# Live demo: original vs refactored smolagents

This demo shows that smolagents still works after an LLM refactored it, and what the tests did not catch.

| Folder or file | What it is |
|---|---|
| `original/` | smolagents as Hugging Face published it (commit `96f33fa`; one test image is left out) |
| `refactored/` | the same code after our pipeline run `codex-baseline`, in which gpt-6-luna (through Codex) kept 7 refactoring steps |
| `demo.sh` | the main demo. No LLM runs: the agent's replies are scripted, so both versions get exactly the same input |
| `demo_llm.sh` | the same weather task with a real LLM: Qwen 7B or Codex |
| `agent_demo.py`, `agent_llm.py`, `bug_demo.py` | the small programs that the two scripts run |

## Before you start

1. Use the Mac where the project was set up. The scripts use the Python environment in `~/cis566-final`, so don't delete
   that folder. On another computer, set `PY` to a Python that has smolagents' test dependencies and `lizard`, for
   example `PY=/path/to/python bash demo.sh`. We have only tested the demo on this Mac.
2. Open Terminal, make the window wide and the text large (Cmd and +), and go to this folder:

   ```bash
   cd "$HOME/Desktop/U-M Dearborn/cis566-software arch/demo"
   ```

## Demo 1: scripted replies (main demo)

```bash
bash demo.sh
```

It takes about 40 seconds plus talking. Press Enter to go on after parts 1, 2 and 3.

1. **Structure:** complexity of the two worst functions. `evaluate_ast` goes from 58 to 4, `to_json_safe` from 43 to 3.
2. **Behavior:** the same agent task on both versions. The script compares the outputs and prints `IDENTICAL output`.
3. **Tests:** smolagents' own tests for the interpreter and the serializer. Expect 452 passed on both versions.
4. **What the tests missed:** `[*a, 3]` gives `[[1, 2], 3]` on the original and crashes on the refactored version. This
   error is expected. Plain Python gives `[1, 2, 3]`, so the original is not right either.

To show part 2 in two windows side by side, run one command in each:

```bash
bash demo.sh old
```

```bash
bash demo.sh new
```

To run the whole test suite on both versions at the same time (about 4 minutes; start it before you present):

```bash
bash demo.sh full
```

Expect 893 passed, 31 failed and 3 errors on both. The same tests fail on the original, so the refactoring did not cause
the failures.

## Demo 2: a real LLM

Here the LLM writes the code that the agent runs. The weather numbers are still fixed (Dearborn 14, Detroit 11, Ann Arbor
9), so the right answer is always Dearborn.

### With Qwen 7B (local, no internet)

1. Check that Ollama is running and has the model. The list must contain `qwen2.5-coder:7b`:

   ```bash
   ollama list
   ```

   If it cannot connect, run `ollama serve` in another Terminal window. If the model is missing, run
   `ollama pull qwen2.5-coder:7b` (4.7 GB).
2. Run it on both versions:

   ```bash
   bash demo_llm.sh qwen
   ```

### With Codex (gpt-6-luna, needs internet)

1. Check that you are logged in. If not, run `codex login`:

   ```bash
   codex login status
   ```

2. Run it on both versions. This uses a little of your ChatGPT plan's Codex limit:

   ```bash
   bash demo_llm.sh codex
   ```

### One version only

Add `old` (original) or `new` (refactored), for example in two windows side by side:

```bash
bash demo_llm.sh qwen old
```

```bash
bash demo_llm.sh qwen new
```

The same works with `codex`.

### What to expect

- **Time:** about 10 seconds per version with either model. The first Qwen run is slower, because the model has to load,
  so run it once before you present.
- **Qwen's output:** the script uses fixed settings (temperature 0 and a fixed seed). In our last test, 6 runs on each
  version all gave the same code and the same answer. With Ollama's default settings the output varied, and in one run on
  the refactored version Qwen called a tool that does not exist and took 66 seconds.
- **Codex's output:** its settings cannot be fixed, so the code and the number of steps can change from run to run, also
  on the same version. Compare only the final answer. It was correct in 3 of 3 runs on each version.
- **What it shows:** a real LLM can use both versions for this task. It is one easy task, so it does not prove that the
  behavior is the same in general, and the times do not show which version is faster.
- **If it goes wrong:** the LLM can make a mistake or write code that hits the bug from part 4. Run it again, or go back
  to `bash demo.sh`, which gives the same result every time.

## Which LLM did what?

- **The refactoring:** gpt-6-luna through the Codex CLI wrote the code in `refactored/` before the demo, on 2026-12-04.
  A pipeline run takes about 12 to 15 minutes, so we do not run it live.
- **Demo 1:** no LLM.
- **Demo 2:** Qwen2.5-Coder 7B or gpt-6-luna answers the weather question. It does not refactor anything.
