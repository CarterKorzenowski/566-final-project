# LLM Refactoring Pipeline

This directory contains the implementation outline and a code-only source
analysis prototype for the checked-out SmolAgents repository.

## Scope

The initial implementation analyzes Python source under:

```text
smolagents/src/smolagents
```

The architecture-analysis stage uses Python's AST parser to inventory modules,
classes, functions, imports, and line counts. It does not load or call SmolAgents,
Ollama, Codex, or any other model. It does not modify source files.

## Planned stages

1. **Source inventory**
   - Recursively find `*.py` files.
   - Produce module, class, function, and import summaries.
   - Build a manifest of each source file.
2. **Architecture and pattern analysis (future LLM stage)**
   - Rank applicable Gang of Four design patterns.
   - Identify one or two real source locations for each pattern.
   - Return structured JSON with risk and behavior-preservation notes.
   - This stage is separate from the current code-only inventory prototype.
3. **Candidate generation**
   - Convert the highest-priority pattern into an isolated refactoring task.
   - Prompt the model with the relevant files and public API constraints.
   - Store every proposed patch in an experiment run.
4. **Validation**
   - Compile and lint candidate code.
   - Run focused and full SmolAgents tests.
   - Add structural tests for each checklist item.
   - Reject patches that alter behavior or fail to parse.
5. **Metrics and classification**
   - Compare complexity, LOC, duplication, coupling, tests, and runtime.
   - Classify candidates as refactoring, conditional refactoring, or not a refactoring.

## Directory layout

```text
llm_pipeline/
├── README.md
├── architecture_analysis.py
├── source_inventory.py
├── prompt_templates/
│   └── pattern_analysis.txt
└── output_schemas/
    └── pattern_analysis.json
```

Additional stage modules should be added as the implementation progresses:

```text
candidate_generation.py
validation.py
metrics.py
runs/
```

## Code-only inventory

The inventory stage creates an AST-based index of modules, classes, functions,
class-qualified methods, module-level bindings, imports, and line counts. It does not call a model:

```bash
python llm_pipeline/architecture_analysis.py
```

## LLM pattern analysis

The separate `llm_pattern_analysis.py` stage supplies actual Python source code
and the pattern prompt to LiteLLM directly. It does not run a SmolAgents agent.
By default, it uses local Qwen through Ollama. Large source files are split into
bounded segments, analyzed in batches, then findings are consolidated into a
package-level ranking. Qwen uses Ollama's native `/api/chat` endpoint and passes
the output JSON Schema through Ollama's `format` field for constrained output.

First inspect the prompts and source batches without calling a model:

```bash
python llm_pipeline/llm_pattern_analysis.py --dry-run
```

Then run the analysis:

```bash
python llm_pipeline/llm_pattern_analysis.py --provider qwen
```

Each analysis batch contains a single source file (a large file may span
multiple batches). To continue from a file after an interrupted run, pass that
run directory and the source-relative file path:

```bash
python llm_pipeline/llm_pattern_analysis.py \
  --provider gemini \
  --resume-from llm_pipeline/runs/<previous-run> \
  --start-from agents.py
```

The new run revalidates and reuses the saved responses for files before
`agents.py`, then processes that file and the remaining modules. The previous
run must contain prompts and responses for all earlier files; source file paths
and line counts must match. New runs also record source hashes for stronger
resume checks.

Codex remains optional:

```bash
python llm_pipeline/llm_pattern_analysis.py --provider codex
```

Google AI Studio Gemini is also available. Store `GEMINI_API_KEY` in the
workspace `.env` file and select the provider:

```bash
python llm_pipeline/llm_pattern_analysis.py --provider gemini
```

The default Gemini model is `gemini/gemini-2.5-flash`. Override the model with
`--model gemini/<model-id>` or the key variable with `--api-key-env`. Gemini
requests use LiteLLM's strict JSON Schema response format; Codex uses JSON mode.

The run directory stores prompts, raw model responses, source inventory,
metadata, and the final `pattern_analysis.json`. Use `--max-batch-chars` to
adjust the source segment size.

## Implementation notes

- The source inventory is an index; the LLM analysis stage includes source code.
- Candidate source changes belong in git worktrees or copies, never directly in
  the baseline checkout.
- Prompts and raw model responses are saved with each run for reproducibility.
