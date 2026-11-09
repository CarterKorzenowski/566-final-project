# Strategy in smolagents: CodeAgent's output format

**CIS 566 Final Project · Strategy pattern · 2026-11-08**
One complete pass of the method from our proposal: *architecture analysis → refactoring opportunity → LLM-assisted refactoring → behavior validation → before/after evaluation → classification.*

## Quick start (from the repo root, with the repo's `.venv` active)

```powershell
pip install -r patterns/strategy-output-format/requirements-test.txt   # once
cd patterns/strategy-output-format
$env:PYTHONPATH="src"; python -m pytest tests -q    # our 23 tests on the refactored code
```

`src/smolagents/` is a vendored copy of smolagents **v1.26.0** (Apache-2.0, see `src/LICENSE-smolagents`). It is unchanged except for `agents.py`. The repo's top-level `main.py` and `requirements.txt` still run the original smolagents installed from PyPI, which is the baseline.

---

## 1. Results at a glance

| | Original | Refactored |
| --- | --- | --- |
| `CodeAgent._step_stream` cyclomatic / cognitive complexity | 21 / 27 | **15 / 19** |
| `CodeAgent.__init__` cyclomatic / cognitive complexity | 14 / 15 | 13 / 13 |
| Places that check the output-format flag | 4, across 2 methods | **1** (strategy chosen once in `__init__`) |
| Most complex new method | n/a | 3 |
| Upstream tests (567), per-test outcome | 560 pass · 2 fail* · 5 skip | **identical, test by test** |
| Step probe (10 scenarios × every observable) | n/a | **identical output** |
| Our unit tests (23) | 18 pass · 5 skip (pattern tests) | 23 pass |
| Speed of one agent step (fake instant model) | ~1.1–1.2 ms | ~1.1–1.2 ms (no measurable change) |
| `CodeAgent` coupling (CBO) | 21 | 24 |

\* The 2 failures need PyTorch, which isn't installed in the test environment. They fail identically on both versions and don't touch `CodeAgent`'s output format.

**Proposed classification: Refactoring.** Structure improved, and every behavior requirement is met with evidence. See §8 for the one caveat.

---

## 2. The problem

`CodeAgent` asks the LLM for Python code, pulls the code out of the reply, and runs it. It supports **two output formats**, chosen by one constructor flag, `use_structured_outputs_internally`:

| | Code-block format (default) | Structured JSON format |
| --- | --- | --- |
| The model writes… | free text with code between `<code>` … `</code>` | JSON `{"thought": ..., "code": ...}` |
| Prompt templates | `code_agent.yaml` | `structured_code_agent.yaml` |
| Extra argument to the model | none | `response_format=CODEAGENT_RESPONSE_FORMAT` (forces JSON) |
| After generation | append `</code>` if missing (nudges later replies to end with it) | keep the reply as is |
| Getting the code | `parse_code_blobs(...)` | `json.loads(...)["code"]`, strip tags if present |

In the original code, **that one flag is checked in four separate places**:
- once in `__init__` (which template file to load);
- three times inside `_step_stream`, a 127-line method that also handles streaming, logging and execution.

```python
if self._use_structured_outputs_internally:            # place 1 (__init__)
    prompt_templates = ... "structured_code_agent.yaml" ...
else:
    prompt_templates = ... "code_agent.yaml" ...
...
if self._use_structured_outputs_internally:            # place 2 (_step_stream)
    additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
...
if not self._use_structured_outputs_internally:        # place 3
    if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
        output_text += self.code_block_tags[1]
        ...
...
if self._use_structured_outputs_internally:            # place 4
    code_action = json.loads(output_text)["code"] ...
else:
    code_action = parse_code_blobs(output_text, self.code_block_tags)
```

Why that's a design problem:
- **Scattered knowledge:** everything about "the JSON format" is spread across two methods, mixed in with unrelated logic.
- **Open/Closed violation:** a third format (say XML, or a provider's native code tool) would need a new branch in all four places.
- **Measured:** `_step_stream` has CC 21 and cognitive 27, with a "too many branches" smell (A8 hotspot **H5**).

## 3. The pattern in 60 seconds

Strategy [W7-S032–W7-S061]: *define a family of interchangeable algorithms, put each in its own class, and let the context delegate to whichever one it holds.* It's the course's Duck example: a `Duck` doesn't contain `if rubber: ... elif decoy: ...`. It holds a `FlyBehavior` object and calls `performFly()`.

| Course participant | In our code | Job |
| --- | --- | --- |
| **Strategy** | `CodeOutputFormat` (abstract) | The interface: "how CodeAgent asks for code and reads it back" |
| **ConcreteStrategy** | `CodeBlockOutputFormat`, `StructuredJsonOutputFormat` | One class per output format |
| **Context** | `CodeAgent` | Holds one format in `self.output_format` and delegates to it |
| **Client** (selects strategy) | `CodeAgent.__init__` | Picks the format once, from the existing flag |

Duck analogy: `CodeAgent` = `Duck`, `CodeOutputFormat` = `FlyBehavior`, the two formats = `FlyWithWings` / `FlyNoWay`, and `self.output_format.extract_code(...)` = `performFly()`.

```mermaid
classDiagram
    class CodeOutputFormat {
        <<abstract>>
        +prompt_templates_file: str
        +load_prompt_templates() PromptTemplates
        +generation_kwargs()* dict
        +finalize_output_text(output_text, code_block_tags)*
        +extract_code(output_text, code_block_tags)* str
    }
    class CodeBlockOutputFormat {
        prompt_templates_file = "code_agent.yaml"
    }
    class StructuredJsonOutputFormat {
        prompt_templates_file = "structured_code_agent.yaml"
    }
    class CodeAgent {
        +output_format: CodeOutputFormat
        +__init__(..., use_structured_outputs_internally)
        +_step_stream(memory_step)
    }
    CodeOutputFormat <|-- CodeBlockOutputFormat
    CodeOutputFormat <|-- StructuredJsonOutputFormat
    CodeAgent o--> CodeOutputFormat : delegates to
```

## 4. Code walkthrough (read in this order)

All changes are in **one file**: `src/smolagents/agents.py`: the strategy classes before `class CodeAgent` (lines 1505–1581) and four small edits inside `CodeAgent`. Nothing else in smolagents changed. Every changed region is marked with a `CIS-566 Refactoring` comment block (begin/end), so it's easy to find and to tell apart from original smolagents code. `changes.diff` shows the exact diff.

**① `CodeOutputFormat` (line 1519): the Strategy interface.**
- Three abstract methods, one per format-specific decision in `_step_stream`:
  - `generation_kwargs()`: extra arguments for the model call;
  - `finalize_output_text(text, tags)`: clean up the reply before it's stored;
  - `extract_code(text, tags)`: get the Python code out of the reply.
- One shared method, `load_prompt_templates()`, which loads the YAML file named by the subclass's `prompt_templates_file`. That covers the fourth decision, the one in `__init__`, without repeating the loading code.

**② `CodeBlockOutputFormat` (line 1542): the default ConcreteStrategy.**
- No extra model arguments.
- Appends the closing tag if it's missing.
- Extracts code with `parse_code_blobs`.

This is exactly the original "else" logic, moved here.

**③ `StructuredJsonOutputFormat` (line 1561): the JSON ConcreteStrategy.**
- Adds `response_format=CODEAGENT_RESPONSE_FORMAT`.
- Leaves the reply untouched.
- Reads `"code"` from the JSON and strips code tags if the model put them there.

This is exactly the original "if" logic, moved here.

**④ `CodeAgent.__init__` (line 1628): choosing the strategy.**
```python
self.output_format: CodeOutputFormat = (
    StructuredJsonOutputFormat() if use_structured_outputs_internally else CodeBlockOutputFormat()
)
prompt_templates = prompt_templates or self.output_format.load_prompt_templates()
```
This is the only place the flag is read now. The constructor's parameters didn't change, so nobody using smolagents has to change their code.

**⑤ `CodeAgent._step_stream`: three one-line delegations.**
- Line 1736: `additional_args = self.output_format.generation_kwargs()`
- Lines 1773–1774: `output_text = self.output_format.finalize_output_text(output_text, self.code_block_tags)`, followed by storing it in `memory_step.model_output_message.content`. Before this line the stored content already equals `output_text`, so the assignment changes it exactly when the original appended the tag.
- Line 1786: `code_action = self.output_format.extract_code(output_text, self.code_block_tags)`

Everything else in `_step_stream` (streaming, logging, executing the code, error handling) is untouched.

### Trace: one step in JSON mode

1. `CodeAgent(..., use_structured_outputs_internally=True)`. `__init__` creates a `StructuredJsonOutputFormat` and loads `structured_code_agent.yaml` through it.
2. `_step_stream` asks the strategy for extra arguments and gets `{"response_format": ...}`. These go to `model.generate`, so the model is forced to answer in JSON.
3. The model replies `{"thought": "add", "code": "x = 6 * 7\nx"}`. `finalize_output_text` returns it unchanged, and it's stored in memory.
4. `extract_code` parses the JSON and returns `x = 6 * 7\nx`. The executor runs it and the step yields `ToolCall`, then `ActionOutput(42)`.

In code-block mode the same four calls go to `CodeBlockOutputFormat`, and `CodeAgent` doesn't know or care which one it has.

## 5. Design decisions (and why)

| Decision | Why |
| --- | --- |
| **Select the strategy from the existing flag**, not a new constructor parameter | Keeps the public API identical, which is the behavior-preservation constraint. A third format can still be plugged in by assigning `agent.output_format` (shown in a test). |
| **Template loading is a concrete method on the base class** | Both formats load a YAML file the same way and differ only in its name, so only the name is per-strategy. |
| **Strategies are stateless** (no `__init__`, no attributes) | `code_block_tags` stays on `CodeAgent`, where users configure it, and is passed in. That way the tags can't get out of sync. |
| **Leave streaming vs non-streaming alone** | It's a different axis of variation (and duplicated with `ToolCallingAgent`). Mixing it in would make this change bigger and harder to verify; it's a possible next iteration. |
| **Keep `self._use_structured_outputs_internally`** | Backward compatibility for anything that reads it. |

## 6. How to make your own edits

**Add a third output format.** Example: the whole reply is code, with no tags.
```python
class WholeReplyIsCodeFormat(CodeOutputFormat):
    prompt_templates_file = "code_agent.yaml"          # or your own YAML in smolagents/prompts
    def generation_kwargs(self):
        return {}
    def finalize_output_text(self, output_text, code_block_tags):
        return output_text
    def extract_code(self, output_text, code_block_tags):
        return output_text.strip()
```
Then either assign `agent.output_format = WholeReplyIsCodeFormat()` after creating the agent, or extend the selection line in `__init__`. **No change to `_step_stream` is needed.** That's the Open/Closed benefit, and `test_new_format_plugs_in_without_editing_code_agent` demonstrates it.

**Change how one format behaves.** Edit only that class. For example, to stop appending the closing tag, change `CodeBlockOutputFormat.finalize_output_text`. Expect `test_step_stores_and_extracts_the_same_as_original` to fail, correctly, because you changed behavior; update its expected values.

**After any edit, run** (from this folder, in your venv, PowerShell):
```powershell
$env:PYTHONPATH="src"
python -m pytest tests -q                                                  # our 23 tests (~3 s)
python -m pytest upstream/tests/test_agents.py upstream/tests/test_utils.py -q   # most relevant upstream tests
```
Expect **2 failures** in `test_agents.py` unless PyTorch/transformers are installed (`test_transformers_toolcalling_agent`, `test_multiagents_save`). They fail the same way on both versions. For the original code, clear the variable: `Remove-Item Env:PYTHONPATH`. Python then uses the smolagents 1.26.0 installed in your venv. The full upstream set used for validation: `test_local_python_executor.py`, `test_agents.py`, `test_final_answer.py`, `test_utils.py`, `test_memory.py`, `test_monitoring.py`. One-time extras needed by those tests: `pip install -r requirements-test.txt`.

## 7. Evidence

The step probe, mutation checks, speed check, metric runs and raw result files are kept in the project's working files rather than in this repository. The numbers below come from them.

### 7.1 Behavior preservation

| Check | Result |
| --- | --- |
| Upstream tests: executor, agents, final answer, utils, memory, monitoring (567) | Same outcome for **every one of the 567 tests** |
| Step probe: 10 scenarios (both formats; streaming and not; missing or present closing tag; empty reply; tags inside JSON; invalid JSON; missing `"code"` key; no code block). It records the model-call arguments, stored text, extracted code, error messages, event order and a system-prompt fingerprint | Outputs of the original and refactored versions are **byte-for-byte identical** |
| Our equivalence tests (18): run on both versions | Pass on both |
| Mutation checks: four plausible mistakes in the strategies | smolagents' own tests catch **only 1 of 4**. Forgetting `response_format`, loading the wrong template and not stripping tags in JSON mode all pass the 560 upstream tests. **Our tests catch all 4.** |

**Found along the way, preserved on purpose:** in code-block mode an **empty model reply is not an error**. It's treated as empty code and "runs" successfully. A refactoring must keep existing behavior, so `codeblock_empty_reply` pins it. It's worth mentioning in the report.

### 7.2 Structural metrics (A8 pipeline, unchanged; both versions measured in the same environment)

| Scope | Metric | Before | After |
| --- | --- | --- | --- |
| `CodeAgent._step_stream` | Cyclomatic / cognitive complexity | 21 / 27 | 15 / 19 |
| `CodeAgent._step_stream` | Code lines (excluding comments) · smells | 108 · 3 (too-many-branches, -locals, -statements) | 100 · 2 (branches smell gone) |
| `CodeAgent.__init__` | Cyclomatic / cognitive complexity | 14 / 15 | 13 / 13 |
| `CodeAgent` class | WMC (sum of method complexity) | 49 | 42 |
| `CodeAgent` class | CBO (coupling) | 21 | 24 |
| `agents` module | Mean CC · cognitive sum · pylint smells | 5.29 · 330 · 22 | 4.49 · 323 · 21 |
| Package | Classes · functions+methods · SLOC | 93 · 417 · 8,463 | 96 · 427 · 8,482 |
| Package | Mean CC · functions with CC > 20 | 4.47 · 8 | 4.38 · 7 |
| Package | Classes with LCOM4 > 1 | 14 | 16 (the two concrete strategies, see note) |

Notes:
- **Trade-off:** complexity moved out of `CodeAgent` into three small classes (largest method CC 3). In exchange, `CodeAgent` now *depends* on those classes, so CBO goes from 21 to 24. Higher coupling to small, stable abstractions is the usual cost of Strategy.
- **LCOM4 artifact:** each concrete strategy scores LCOM4 = 3 because its three methods share no instance attributes. They're deliberately stateless. That's threat to validity #2 in the A8 report ("static-method namespaces score as non-cohesive"), not a real cohesion problem.
- **Environment:** both versions were measured with Python 3.10. A8 was recorded with 3.13, which shifts radon's logical-line count in four untouched modules.
- **The maintainability index** for `agents.py` moves 1.62 → 1.15. It's clamped near 0 for large modules, so it's supplementary only (A8 threat #7).

### 7.3 Operational effects

One extra method call per decision. One full action step with an instant fake model takes about 1.1–1.2 ms before and after, which is within measurement noise. Against a real LLM call (~2.9 s per step, A5) the difference is zero for practical purposes.

## 8. Classification (per our proposal)

**Refactoring.**
- Structure measurably improved: `_step_stream` CC 21 → 15, one smell removed, and the format logic now lives in one place per format.
- Every behavior requirement is met: 567 upstream tests are identical, the 10-scenario probe is byte-identical, and all 18 equivalence tests pass.
- Upstream's weak coverage of JSON mode is compensated by our tests, with a mutation check as proof.

**Caveat to note in the report:** the original re-read the private attribute `_use_structured_outputs_internally` at *every step*; now the format is chosen once, at construction. Code that flipped that private attribute on an existing agent would behave differently. Nothing in smolagents or its tests does this, and the attribute is private (leading underscore), so it's outside the public behavior we preserve.

## 9. How the LLM was used

See `prompt/`:
- `01-prompt.md`: the exact prompt, with context, measured smell, pattern, constraints and the full original code including imports and class header.
- `02-response-and-candidates.md`: the response summary and risks.
- `candidate-1.diff`: the accepted candidate.

There was one candidate and it was accepted with no logic changes. The only later edits are comment-only: the `CIS-566 Refactoring` marker blocks. Giving the LLM the full surrounding context (decorators, imports, class header) meant no candidate had to be rejected.

## 10. Possible next iteration (for A20)

- **Generation mode as a second Strategy:** streaming vs non-streaming generation is duplicated almost line for line in `CodeAgent._step_stream` and `ToolCallingAgent._step_stream`, and moving it out would also reduce duplication. It's harder, because the streaming path is a generator: it would need `chat_message = yield from strategy.generate(...)`.
- **Optional public parameter:** `CodeAgent(output_format=...)`, so users can pass a custom format without assigning the attribute afterwards. This is an API addition, so it should be classified separately.

## 11. Presentation talking points

1. **Why this target:** one boolean flag decided four things in two methods. Format knowledge was scattered, and `_step_stream` had CC 21 with a "too many branches" smell (A8 hotspot H5). This is the textbook case for Strategy, just like the course's Duck/FlyBehavior example.
2. **The result:** `_step_stream` CC 21 → 15, cognitive 27 → 19. Each output format is now one small class. A new format is a new class, with no edits to `CodeAgent`.
3. **The interesting finding:** smolagents' own 560 passing tests let 3 of 4 deliberately broken versions through. JSON mode is barely tested upstream. Proving behavior was preserved required our own tests and a step-by-step probe.
4. **The trade-off, shown honestly:** coupling (CBO) went from 21 to 24, and there are 3 more classes. Strategy trades a little coupling for a lot less branching.

## 12. Files

| Path | Contents |
| --- | --- |
| `src/smolagents/` | Full smolagents v1.26.0 with the refactored `agents.py` (license: `src/LICENSE-smolagents`) |
| `requirements-test.txt` | Everything needed to re-run the validation |
| `changes.diff` | Exact diff against the original `agents.py` |
| `tests/test_output_format_strategy.py` | Our 23 unit tests (18 equivalence + 5 pattern) |
| `upstream/tests/` | smolagents v1.26.0 test suite (unchanged; the folder must be named `tests`) |
| `prompt/` | Prompt, response log, accepted candidate |
