# Response log: Strategy refactoring of CodeAgent's output format

Prompt: `01-prompt.md` (2026-11-08). LLM: Claude (configured model `claude-opus-5-5`).

**Threat to validity:** the response was generated in the same working session that analyzed the code, so the LLM had more context than the prompt alone. For a clean replication, paste `01-prompt.md` into a fresh chat and compare its answer with `candidate-1.diff`.

## Candidates

| # | File | Result | Accepted? |
| --- | --- | --- | --- |
| 1 | `candidate-1.diff` | Imports cleanly. Passes ruff lint + format unchanged. 567 upstream tests identical test by test. 10-scenario probe identical. 23/23 own tests pass. | **Yes** |

**Later edits:** none to the logic. Comment-only `CIS-566 Refactoring` begin/end marker blocks were added afterwards around every changed region.

**Prompt design note:** the prompt included the class header, the imports and both full methods, so the candidate had the full surrounding context. No candidate needed to be rejected.

## LLM's explanation (summary of the response)

- **Participants:**
  - **Strategy** = `CodeOutputFormat` (abstract: `generation_kwargs`, `finalize_output_text`, `extract_code`; shared `load_prompt_templates` driven by `prompt_templates_file`).
  - **ConcreteStrategy** = `CodeBlockOutputFormat` (default) and `StructuredJsonOutputFormat`.
  - **Context** = `CodeAgent`, which holds `self.output_format` and delegates at the four former `if` sites.
  - **Client/selection** = `CodeAgent.__init__`, which picks the strategy from the unchanged `use_structured_outputs_internally` flag.
- **Equivalence argument for the closing-tag step:** before that line, `memory_step.model_output_message.content` already equals `output_text` in both the streaming and non-streaming branches. So assigning the finalized text unconditionally changes the stored content exactly when the original appended the tag, and is a no-op otherwise.
- **Risks named:**
  1. The original re-read `self._use_structured_outputs_internally` at every step. Code that flips that *private* attribute after construction would now have no effect, because the strategy is chosen once in `__init__`. No upstream code or test does this.
  2. `CodeAgent` gains a public attribute, `output_format`. This adds to the API without changing existing behavior.
  3. `CodeAgent`'s coupling count rises, because it now references the strategy classes.
