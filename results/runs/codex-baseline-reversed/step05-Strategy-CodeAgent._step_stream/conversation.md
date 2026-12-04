===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `CodeAgent._step_stream` in `src/smolagents/agents.py`
(cyclomatic complexity 21, cognitive complexity 28, 108 lines).
Why this target was chosen: It switches between streaming and non-streaming model output, making the output mode a natural choice between interchangeable strategies.

## How to apply Strategy here
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.

## The function to refactor
```python
    def _step_stream(
        self, memory_step: ActionStep
    ) -> Generator[ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput]:
        """
        Perform one step in the ReAct framework: the agent thinks, acts, and observes the result.
        Yields ChatMessageStreamDelta during the run if streaming is enabled.
        At the end, yields either None if the step is not final, or the final answer.
        """
        memory_messages = self.write_memory_to_messages()

        input_messages = memory_messages.copy()
        ### Generate model output ###
        memory_step.model_input_messages = input_messages
        stop_sequences = ["Observation:", "Calling tools:"]
        if self.code_block_tags[1] not in self.code_block_tags[0]:
            # If the closing tag is contained in the opening tag, adding it as a stop sequence would cut short any code generation
            stop_sequences.append(self.code_block_tags[1])
        try:
            additional_args: dict[str, Any] = {}
            if self._use_structured_outputs_internally:
                additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
            if self.stream_outputs:
                output_stream = self.model.generate_stream(
                    input_messages,
                    stop_sequences=stop_sequences,
                    **additional_args,
                )
                chat_message_stream_deltas: list[ChatMessageStreamDelta] = []
                with Live("", console=self.logger.console, vertical_overflow="visible") as live:
                    for event in output_stream:
                        chat_message_stream_deltas.append(event)
                        live.update(
                            Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
                        )
                        yield event
                chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
                memory_step.model_output_message = chat_message
                output_text = chat_message.content
            else:
                chat_message: ChatMessage = self.model.generate(
                    input_messages,
                    stop_sequences=stop_sequences,
                    **additional_args,
                )
                memory_step.model_output_message = chat_message
                output_text = chat_message.content
                self.logger.log_markdown(
                    content=output_text or "",
                    title="Output message of the LLM:",
                    level=LogLevel.DEBUG,
                )

            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text

            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
            raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e

        ### Parse output ###
        try:
            if self._use_structured_outputs_internally:
                code_action = json.loads(output_text)["code"]
                code_action = extract_code_from_text(code_action, self.code_block_tags) or code_action
            else:
                code_action = parse_code_blobs(output_text, self.code_block_tags)
            code_action = fix_final_answer_code(code_action)
            memory_step.code_action = code_action
        except Exception as e:
            error_msg = f"Error in code parsing:\n{e}\nMake sure to provide correct code blobs."
            raise AgentParsingError(error_msg, self.logger)

        tool_call = ToolCall(
            name="python_interpreter",
            arguments=code_action,
            id=f"call_{len(self.memory.steps)}",
        )
        yield tool_call
        memory_step.tool_calls = [tool_call]

        ### Execute action ###
        self.logger.log_code(title="Executing parsed code:", content=code_action, level=LogLevel.INFO)
        try:
            code_output = self.python_executor(code_action)
            execution_outputs_console = []
            if len(code_output.logs) > 0:
                execution_outputs_console += [
                    Text("Execution logs:", style="bold"),
                    Text(code_output.logs),
                ]
            observation = "Execution logs:\n" + code_output.logs
        except Exception as e:
            if hasattr(self.python_executor, "state") and "_print_outputs" in self.python_executor.state:
                execution_logs = str(self.python_executor.state["_print_outputs"])
                if len(execution_logs) > 0:
                    execution_outputs_console = [
                        Text("Execution logs:", style="bold"),
                        Text(execution_logs),
                    ]
                    memory_step.observations = "Execution logs:\n" + execution_logs
                    self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
            error_msg = str(e)
            if "Import of " in error_msg and " is not allowed" in error_msg:
                self.logger.log(
                    "[bold red]Warning to user: Code execution failed due to an unauthorized import - Consider passing said import under `additional_authorized_imports` when initializing your CodeAgent.",
                    level=LogLevel.INFO,
                )
            raise AgentExecutionError(error_msg, self.logger)

        truncated_output = truncate_content(str(code_output.output))
        observation += "Last output from code snippet:\n" + truncated_output
        memory_step.observations = observation

        if not code_output.is_final_answer:
            execution_outputs_console += [
                Text(
                    f"Out: {truncated_output}",
                ),
            ]
        self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
        memory_step.action_output = code_output.output
        yield ActionOutput(output=code_output.output, is_final_answer=code_output.is_final_answer)
```

## Context
Imports at the top of the file:
```python
import importlib
import json
import os
import tempfile
import textwrap
import time
import warnings
from abc import ABC, abstractmethod
from collections.abc import Callable, Generator
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextvars import copy_context
from dataclasses import dataclass
from logging import getLogger
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Type, TypeAlias, TypedDict, Union
import yaml
from huggingface_hub import create_repo, metadata_update, snapshot_download, upload_folder
from jinja2 import StrictUndefined, Template
from rich.console import Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text
from .agent_types import AgentAudio, AgentImage, handle_agent_output_types
from .default_tools import TOOL_MAPPING, FinalAnswerTool
from .local_python_executor import BASE_BUILTIN_MODULES, LocalPythonExecutor, PythonExecutor, fix_final_answer_code
from .memory import (
    ActionStep,
    AgentMemory,
    CallbackRegistry,
    FinalAnswerStep,
    MemoryStep,
    PlanningStep,
    SystemPromptStep,
    TaskStep,
    Timing,
    ToolCall,
)
from .models import (
    CODEAGENT_RESPONSE_FORMAT,
    MODEL_REGISTRY,
    ChatMessage,
    ChatMessageStreamDelta,
    ChatMessageToolCall,
    MessageRole,
    Model,
    agglomerate_stream_deltas,
    parse_json_if_needed,
)
from .monitoring import (
    YELLOW_HEX,
    AgentLogger,
    LogLevel,
    Monitor,
    TokenUsage,
)
from .remote_executors import BlaxelExecutor, DockerExecutor, E2BExecutor, ModalExecutor
from .tools import BaseTool, Tool, validate_tool_arguments
from .utils import (
    AgentError,
    AgentExecutionError,
    AgentGenerationError,
    AgentMaxStepsError,
    AgentParsingError,
    AgentToolCallError,
    AgentToolExecutionError,
    create_agent_gradio_app_template,
    extract_code_from_text,
    is_valid_name,
    make_init_file,
    parse_code_blobs,
    truncate_content,
)
```

The function is a method of this class:
```python
class CodeAgent(MultiStepAgent):
    # methods: __init__, __enter__, __exit__, cleanup, create_python_executor, initialize_system_prompt, _step_stream, to_dict, from_dict
```

Where it is called (keep these calls working):
src/smolagents/agents.py:578: for output in self._step_stream(action_step):
src/smolagents/agents.py:787: return list(self._step_stream(memory_step))[-1]

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `_step_stream` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `_step_stream` must be clearly simpler (fewer branches).
4. New classes, functions and constants go in the "NEW MODULE CODE" block; they are inserted at module level in the
   same file, just before the code that uses them. Do not use names that are not defined or imported.
5. No new third-party dependencies. Do not change any other function and do not touch the tests.

## Output format
Reply with exactly these two sections and nothing else before them:

### NEW MODULE CODE
```python
# new classes / functions / constants / imports needed by the new version (or just "# none")
```

### NEW FUNCTION
```python
# the complete new version of _step_stream, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _CodeOutputStrategy(ABC):
    @abstractmethod
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        raise NotImplementedError


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        output_stream = agent.model.generate_stream(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        chat_message_stream_deltas: list[ChatMessageStreamDelta] = []
        with Live("", console=agent.logger.console, vertical_overflow="visible") as live:
            for event in output_stream:
                chat_message_stream_deltas.append(event)
                live.update(
                    Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
                )
                yield event
        chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        return chat_message, output_text


class _NonStreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        chat_message: ChatMessage = agent.model.generate(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        agent.logger.log_markdown(
            content=output_text or "",
            title="Output message of the LLM:",
            level=LogLevel.DEBUG,
        )
        return chat_message, output_text
```

### NEW FUNCTION
```python
    def _step_stream(
        self, memory_step: ActionStep
    ) -> Generator[ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput]:
        """
        Perform one step in the ReAct framework: the agent thinks, acts, and observes the result.
        Yields ChatMessageStreamDelta during the run if streaming is enabled.
        At the end, yields either None if the step is not final, or the final answer.
        """
        memory_messages = self.write_memory_to_messages()

        input_messages = memory_messages.copy()
        ### Generate model output ###
        memory_step.model_input_messages = input_messages
        stop_sequences = ["Observation:", "Calling tools:"]
        if self.code_block_tags[1] not in self.code_block_tags[0]:
            # If the closing tag is contained in the opening tag, adding it as a stop sequence would cut short any code generation
            stop_sequences.append(self.code_block_tags[1])
        try:
            additional_args: dict[str, Any] = {}
            if self._use_structured_outputs_internally:
                additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
            strategy: _CodeOutputStrategy = (
                _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
            )
            generation = strategy.generate(
                self, input_messages, stop_sequences, additional_args, memory_step
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break

            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text

            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
            raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e

        ### Parse output ###
        try:
            if self._use_structured_outputs_internally:
                code_action = json.loads(output_text)["code"]
                code_action = extract_code_from_text(code_action, self.code_block_tags) or code_action
            else:
                code_action = parse_code_blobs(output_text, self.code_block_tags)
            code_action = fix_final_answer_code(code_action)
            memory_step.code_action = code_action
        except Exception as e:
            error_msg = f"Error in code parsing:\n{e}\nMake sure to provide correct code blobs."
            raise AgentParsingError(error_msg, self.logger)

        tool_call = ToolCall(
            name="python_interpreter",
            arguments=code_action,
            id=f"call_{len(self.memory.steps)}",
        )
        yield tool_call
        memory_step.tool_calls = [tool_call]

        ### Execute action ###
        self.logger.log_code(title="Executing parsed code:", content=code_action, level=LogLevel.INFO)
        try:
            code_output = self.python_executor(code_action)
            execution_outputs_console = []
            if len(code_output.logs) > 0:
                execution_outputs_console += [
                    Text("Execution logs:", style="bold"),
                    Text(code_output.logs),
                ]
            observation = "Execution logs:\n" + code_output.logs
        except Exception as e:
            if hasattr(self.python_executor, "state") and "_print_outputs" in self.python_executor.state:
                execution_logs = str(self.python_executor.state["_print_outputs"])
                if len(execution_logs) > 0:
                    execution_outputs_console = [
                        Text("Execution logs:", style="bold"),
                        Text(execution_logs),
                    ]
                    memory_step.observations = "Execution logs:\n" + execution_logs
                    self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
            error_msg = str(e)
            if "Import of " in error_msg and " is not allowed" in error_msg:
                self.logger.log(
                    "[bold red]Warning to user: Code execution failed due to an unauthorized import - Consider passing said import under `additional_authorized_imports` when initializing your CodeAgent.",
                    level=LogLevel.INFO,
                )
            raise AgentExecutionError(error_msg, self.logger)

        truncated_output = truncate_content(str(code_output.output))
        observation += "Last output from code snippet:\n" + truncated_output
        memory_step.observations = observation

        if not code_output.is_final_answer:
            execution_outputs_console += [
                Text(
                    f"Out: {truncated_output}",
                ),
            ]
        self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
        memory_step.action_output = code_output.output
        yield ActionOutput(output=code_output.output, is_final_answer=code_output.is_final_answer)
```

- Added one strategy per output mode; each owns its existing generation and logging branch.
- `_step_stream` selects the strategy once and retains the shared processing order.

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

31 tests passed before your change and fail now. The first ones:
- `tests.test_agents.TestAgent::test_additional_args_added_to_task`
```
ep
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break
    
            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text
    
            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           'tuple' object is not an iterator

src/smolagents/agents.py:1747: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_code_nontrivial_final_answer_works`
```
ep
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break
    
            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text
    
            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           'tuple' object is not an iterator

src/smolagents/agents.py:1747: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_fails_max_steps`
```
ep
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break
    
            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text
    
            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           'tuple' object is not an iterator

src/smolagents/agents.py:1747: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_fake_code_agent`
```
ep
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break
    
            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text
    
            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           'tuple' object is not an iterator

src/smolagents/agents.py:1747: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_final_answer_checks`
```
ep
            )
            while True:
                try:
                    yield next(generation)
                except StopIteration as result:
                    chat_message, output_text = result.value
                    break
    
            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text
    
            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           'tuple' object is not an iterator

src/smolagents/agents.py:1747: AgentGenerationError
```
The behavior scenarios crashed:
```
Traceback (most recent call last):
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 1732, in _step_stream
    yield next(generation)
          ^^^^^^^^^^^^^^^^
TypeError: 'tuple' object is not an iterator

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "~/cis566-final/final-pipeline/tools/behavior_harness.py", line 689, in <module>
    main()
  File "~/cis566-final/final-pipeline/tools/behavior_harness.py", line 676, in main
    trace, ops = fn()
                 ^^^^
  File "~/cis566-final/final-pipeline/tools/behavior_harness.py", line 645, in <lambda>
    ALL = {**{k: (lambda b=b: run_agent_scenario(b)) for k, b in AGENT_SCENARIOS.items()},
                              ^^^^^^^^^^^^^^^^^^^^^
  File "~/cis566-final/final-pipeline/tools/behavior_harness.py", line 350, in run_agent_scenario
    output = agent.run(task)
             ^^^^^^^^^^^^^^^
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 499, in run
    steps = list(self._run_stream(task=self.task, max_steps=max_steps, images=images))
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 596, in _run_stream
    raise e
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 578, in _run_stream
    for output in self._step_stream(action_step):
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 1747, in _step_stream
    raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
smolagents.utils.AgentGenerationError: Error in generating model output:
'tuple' object is not an iterator

```

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
class _CodeOutputStrategy(ABC):
    @abstractmethod
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> tuple[ChatMessage, str]:
        raise NotImplementedError


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        output_stream = agent.model.generate_stream(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        chat_message_stream_deltas: list[ChatMessageStreamDelta] = []
        with Live("", console=agent.logger.console, vertical_overflow="visible") as live:
            for event in output_stream:
                chat_message_stream_deltas.append(event)
                live.update(
                    Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
                )
                yield event
        chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        return chat_message, output_text


class _NonStreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> tuple[ChatMessage, str]:
        chat_message: ChatMessage = agent.model.generate(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        agent.logger.log_markdown(
            content=output_text or "",
            title="Output message of the LLM:",
            level=LogLevel.DEBUG,
        )
        return chat_message, output_text
```

### NEW FUNCTION
```python
    def _step_stream(
        self, memory_step: ActionStep
    ) -> Generator[ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput]:
        """
        Perform one step in the ReAct framework: the agent thinks, acts, and observes the result.
        Yields ChatMessageStreamDelta during the run if streaming is enabled.
        At the end, yields either None if the step is not final, or the final answer.
        """
        memory_messages = self.write_memory_to_messages()

        input_messages = memory_messages.copy()
        ### Generate model output ###
        memory_step.model_input_messages = input_messages
        stop_sequences = ["Observation:", "Calling tools:"]
        if self.code_block_tags[1] not in self.code_block_tags[0]:
            # If the closing tag is contained in the opening tag, adding it as a stop sequence would cut short any code generation
            stop_sequences.append(self.code_block_tags[1])
        try:
            additional_args: dict[str, Any] = {}
            if self._use_structured_outputs_internally:
                additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
            strategy: _CodeOutputStrategy = (
                _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
            )

            if self.stream_outputs:
                generation = strategy.generate(
                    self, input_messages, stop_sequences, additional_args, memory_step
                )
                while True:
                    try:
                        yield next(generation)
                    except StopIteration as result:
                        chat_message, output_text = result.value
                        break
            else:
                chat_message, output_text = strategy.generate(
                    self, input_messages, stop_sequences, additional_args, memory_step
                )

            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text

            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
            raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e

        ### Parse output ###
        try:
            if self._use_structured_outputs_internally:
                code_action = json.loads(output_text)["code"]
                code_action = extract_code_from_text(code_action, self.code_block_tags) or code_action
            else:
                code_action = parse_code_blobs(output_text, self.code_block_tags)
            code_action = fix_final_answer_code(code_action)
            memory_step.code_action = code_action
        except Exception as e:
            error_msg = f"Error in code parsing:\n{e}\nMake sure to provide correct code blobs."
            raise AgentParsingError(error_msg, self.logger)

        tool_call = ToolCall(
            name="python_interpreter",
            arguments=code_action,
            id=f"call_{len(self.memory.steps)}",
        )
        yield tool_call
        memory_step.tool_calls = [tool_call]

        ### Execute action ###
        self.logger.log_code(title="Executing parsed code:", content=code_action, level=LogLevel.INFO)
        try:
            code_output = self.python_executor(code_action)
            execution_outputs_console = []
            if len(code_output.logs) > 0:
                execution_outputs_console += [
                    Text("Execution logs:", style="bold"),
                    Text(code_output.logs),
                ]
            observation = "Execution logs:\n" + code_output.logs
        except Exception as e:
            if hasattr(self.python_executor, "state") and "_print_outputs" in self.python_executor.state:
                execution_logs = str(self.python_executor.state["_print_outputs"])
                if len(execution_logs) > 0:
                    execution_outputs_console = [
                        Text("Execution logs:", style="bold"),
                        Text(execution_logs),
                    ]
                    memory_step.observations = "Execution logs:\n" + execution_logs
                    self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
            error_msg = str(e)
            if "Import of " in error_msg and " is not allowed" in error_msg:
                self.logger.log(
                    "[bold red]Warning to user: Code execution failed due to an unauthorized import - Consider passing said import under `additional_authorized_imports` when initializing your CodeAgent.",
                    level=LogLevel.INFO,
                )
            raise AgentExecutionError(error_msg, self.logger)

        truncated_output = truncate_content(str(code_output.output))
        observation += "Last output from code snippet:\n" + truncated_output
        memory_step.observations = observation

        if not code_output.is_final_answer:
            execution_outputs_console += [
                Text(
                    f"Out: {truncated_output}",
                ),
            ]
        self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
        memory_step.action_output = code_output.output
        yield ActionOutput(output=code_output.output, is_final_answer=code_output.is_final_answer)
```

- The streaming strategy is consumed as a generator; the non-streaming strategy returns its result directly.
- Each strategy retains its original generation, memory updates, and logging behavior.

===== user =====

Behavior is preserved, but the refactoring does not make the code simpler enough: the target's cyclomatic complexity went from 21 to 22 and its cognitive complexity from 28 to 31; the most complex new function has CCN 2. The target's CCN must drop, its cognitive complexity must not rise, and no new function may be as complex as the original target.

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
class _CodeOutputStrategy(ABC):
    @abstractmethod
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> tuple[ChatMessage, str]:
        raise NotImplementedError


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> tuple[ChatMessage, str]:
        output_stream = agent.model.generate_stream(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        chat_message_stream_deltas: list[ChatMessageStreamDelta] = []
        with Live("", console=agent.logger.console, vertical_overflow="visible") as live:
            for event in output_stream:
                chat_message_stream_deltas.append(event)
                live.update(
                    Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
                )
                yield event
        chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
        memory_step.model_output_message = chat_message
        return chat_message, chat_message.content


class _NonStreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> tuple[ChatMessage, str]:
        chat_message: ChatMessage = agent.model.generate(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        agent.logger.log_markdown(
            content=output_text or "",
            title="Output message of the LLM:",
            level=LogLevel.DEBUG,
        )
        return chat_message, output_text


def _consume_code_output_strategy(
    strategy: _CodeOutputStrategy,
    agent: "CodeAgent",
    input_messages: list,
    stop_sequences: list[str],
    additional_args: dict[str, Any],
    memory_step: ActionStep,
) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
    result = yield from strategy.generate(
        agent, input_messages, stop_sequences, additional_args, memory_step
    )
    return result
```

### NEW FUNCTION
```python
    def _step_stream(
        self, memory_step: ActionStep
    ) -> Generator[ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput]:
        """
        Perform one step in the ReAct framework: the agent thinks, acts, and observes the result.
        Yields ChatMessageStreamDelta during the run if streaming is enabled.
        At the end, yields either None if the step is not final, or the final answer.
        """
        memory_messages = self.write_memory_to_messages()

        input_messages = memory_messages.copy()
        ### Generate model output ###
        memory_step.model_input_messages = input_messages
        stop_sequences = ["Observation:", "Calling tools:"]
        if self.code_block_tags[1] not in self.code_block_tags[0]:
            # If the closing tag is contained in the opening tag, adding it as a stop sequence would cut short any code generation
            stop_sequences.append(self.code_block_tags[1])
        try:
            additional_args: dict[str, Any] = {}
            if self._use_structured_outputs_internally:
                additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
            strategy: _CodeOutputStrategy = (
                _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
            )
            generation = _consume_code_output_strategy(
                strategy, self, input_messages, stop_sequences, additional_args, memory_step
            )
            if self.stream_outputs:
                while True:
                    try:
                        yield next(generation)
                    except StopIteration as result:
                        chat_message, output_text = result.value
                        break
            else:
                chat_message, output_text = next(generation)

            if not self._use_structured_outputs_internally:
                # This adds the end code sequence (i.e. the closing code block tag) to the history.
                # This will nudge subsequent LLM calls to finish with this end code sequence, thus efficiently stopping generation.
                if output_text and not output_text.strip().endswith(self.code_block_tags[1]):
                    output_text += self.code_block_tags[1]
                    memory_step.model_output_message.content = output_text

            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
        except Exception as e:
            raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e

        ### Parse output ###
        try:
            if self._use_structured_outputs_internally:
                code_action = json.loads(output_text)["code"]
                code_action = extract_code_from_text(code_action, self.code_block_tags) or code_action
            else:
                code_action = parse_code_blobs(output_text, self.code_block_tags)
            code_action = fix_final_answer_code(code_action)
            memory_step.code_action = code_action
        except Exception as e:
            error_msg = f"Error in code parsing:\n{e}\nMake sure to provide correct code blobs."
            raise AgentParsingError(error_msg, self.logger)

        tool_call = ToolCall(
            name="python_interpreter",
            arguments=code_action,
            id=f"call_{len(self.memory.steps)}",
        )
        yield tool_call
        memory_step.tool_calls = [tool_call]

        ### Execute action ###
        self.logger.log_code(title="Executing parsed code:", content=code_action, level=LogLevel.INFO)
        try:
            code_output = self.python_executor(code_action)
            execution_outputs_console = []
            if len(code_output.logs) > 0:
                execution_outputs_console += [
                    Text("Execution logs:", style="bold"),
                    Text(code_output.logs),
                ]
            observation = "Execution logs:\n" + code_output.logs
        except Exception as e:
            if hasattr(self.python_executor, "state") and "_print_outputs" in self.python_executor.state:
                execution_logs = str(self.python_executor.state["_print_outputs"])
                if len(execution_logs) > 0:
                    execution_outputs_console = [
                        Text("Execution logs:", style="bold"),
                        Text(execution_logs),
                    ]
                    memory_step.observations = "Execution logs:\n" + execution_logs
                    self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
            error_msg = str(e)
            if "Import of " in error_msg and " is not allowed" in error_msg:
                self.logger.log(
                    "[bold red]Warning to user: Code execution failed due to an unauthorized import - Consider passing said import under `additional_authorized_imports` when initializing your CodeAgent.",
                    level=LogLevel.INFO,
                )
            raise AgentExecutionError(error_msg, self.logger)

        truncated_output = truncate_content(str(code_output.output))
        observation += "Last output from code snippet:\n" + truncated_output
        memory_step.observations = observation

        if not code_output.is_final_answer:
            execution_outputs_console += [
                Text(
                    f"Out: {truncated_output}",
                ),
            ]
        self.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
        memory_step.action_output = code_output.output
        yield ActionOutput(output=code_output.output, is_final_answer=code_output.is_final_answer)
```

- The generator adapter forwards streamed deltas and returns the strategy result for either mode.
- `_step_stream` selects once and delegates mode-specific generation and logging.