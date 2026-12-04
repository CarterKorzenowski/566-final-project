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
    ) -> Generator[ChatMessageStreamDelta]:
        ...


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta]:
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
        return output_text


class _NonStreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta]:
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
        return output_text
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
        strategy = _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
        output_text = yield from strategy.generate(
            self,
            input_messages,
            stop_sequences,
            additional_args,
            memory_step,
        )
        chat_message = memory_step.model_output_message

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

- Added streaming and non-streaming output strategies.
- Delegated model generation while retaining parsing, execution, and logging flow in `_step_stream`.
- The method shown omits the `CodeAgent.` class indentation because it is intended to replace the method body.

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

21 tests passed before your change and fail now. The first ones:
- `tests.test_agents.TestAgent::test_code_nontrivial_final_answer_works`
```
assert '<code>\ndef ...er()\n</code>' == 'Correct!'
  
  - Correct!
  + <code>
  + def nested_answer():
  +     final_answer("Correct!")
  + 
  + nested_answer()
  + </code>
self = <tests.test_agents.TestAgent object at 0x10626f5d0>

        def test_code_nontrivial_final_answer_works(self):
            class FakeCodeModelFinalAnswer(Model):
                def generate(self, messages, stop_sequences=None):
                    return ChatMessage(
                        role=MessageRole.ASSISTANT,
                        content="""<code>
    def nested_answer():
        final_answer("Correct!")
    
    nested_answer()
    </code>""",
                    )
    
            agent = CodeAgent(tools=[], model=FakeCodeModelFinalAnswer())
    
            output = agent.run("Count to 3")
>           assert output == "Correct!"
E           assert '<code>\ndef ...er()\n</code>' == 'Correct!'
E             
E             - Correct!
E             + <code>
E             + def nested_answer():
E             +     final_answer("Correct!")
E             + 
E             + nested_answer()
E             + </code>

tests/test_agents.py:631: AssertionError
```
- `tests.test_agents.TestAgent::test_fake_code_agent`
```
AssertionError: assert False
 +  where False = isinstance('\nThought: I should multiply 2 by 3.6452. special_marker\n<code>\nresult = 2**3.6452\n</code>\n', float)
self = <tests.test_agents.TestAgent object at 0x1062a5850>

    def test_fake_code_agent(self):
        agent = CodeAgent(tools=[PythonInterpreterTool()], model=FakeCodeModel(), verbosity_level=10)
        output = agent.run("What is 2 multiplied by 3.6452?")
>       assert isinstance(output, float)
E       AssertionError: assert False
E        +  where False = isinstance('\nThought: I should multiply 2 by 3.6452. special_marker\n<code>\nresult = 2**3.6452\n</code>\n', float)

tests/test_agents.py:469: AssertionError
```
- `tests.test_agents.TestAgent::test_final_answer_checks`
```
tMessage(role=<MessageRole.SYSTEM: \'system\'>, content=[{\'type\': \'text\', \'text\': \'You are an expert assis... have retried several times, try a completely different approach.\\n"}], tool_calls=None, raw=None, token_usage=None)]'
E        +  where '[ChatMessage(role=<MessageRole.SYSTEM: \'system\'>, content=[{\'type\': \'text\', \'text\': \'You are an expert assis... have retried several times, try a completely different approach.\\n"}], tool_calls=None, raw=None, token_usage=None)]' = str([ChatMessage(role=<MessageRole.SYSTEM: 'system'>, content=[{'type': 'text', 'text': 'You are an expert assistant who c...ve retried several times, try a completely different approach.\n"}], tool_calls=None, raw=None, token_usage=None), ...])
E        +    where [ChatMessage(role=<MessageRole.SYSTEM: 'system'>, content=[{'type': 'text', 'text': 'You are an expert assistant who c...ve retried several times, try a completely different approach.\n"}], tool_calls=None, raw=None, token_usage=None), ...] = write_memory_to_messages()
E        +      where write_memory_to_messages = <smolagents.agents.CodeAgent object at 0x10d41a610>.write_memory_to_messages

tests/test_agents.py:672: AssertionError
```
- `tests.test_agents.TestAgent::test_final_answer_checks_with_agent_access`
```
o validate the final answer
            assert hasattr(agent, "memory"), "Agent should have memory attribute"
            assert hasattr(agent, "state"), "Agent should have state attribute"
            assert hasattr(agent, "task"), "Agent should have task attribute"
    
            # Check that the final answer is related to the task
            if isinstance(final_answer, str):
                return len(final_answer) > 0
            return True
    
        def check_uses_agent_state(final_answer, memory, agent):
            # Use agent state to validate the answer
            if "expected_answer" in agent.state:
                return final_answer == agent.state["expected_answer"]
            return True
    
        # Test with a check that uses agent properties
        agent = CodeAgent(model=FakeCodeModel(), tools=[], final_answer_checks=[check_uses_agent_properties])
        output = agent.run("Dummy task.")
>       assert output == 7.2904  # Should pass the check
        ^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: assert '\nThought: I should multiply 2 by 3.6452. special_marker\n<code>\nresult = 2**3.6452\n</code>\n' == 7.2904

tests/test_agents.py:709: AssertionError
```
- `tests.test_agents.TestAgent::test_function_persistence_across_steps`
```
AssertionError: assert '\n' == 0.5
self = <tests.test_agents.TestAgent object at 0x10626ca90>

    def test_function_persistence_across_steps(self):
        agent = CodeAgent(
            tools=[],
            model=FakeCodeModelFunctionDef(),
            max_steps=2,
            additional_authorized_imports=["numpy"],
        )
        res = agent.run("ok")
>       assert res[0] == 0.5
E       AssertionError: assert '\n' == 0.5

tests/test_agents.py:570: AssertionError
```
7 of 15 recorded agent scenarios (a scripted model drives real agents) now behave differently:
- scenario `code_ast_coverage`:
    `output`: expected '<missing>', got 'Thought: Classes and tools.\n<code>\nclass Account:\n    rate = 0.05\n    def __init__(self, owner, balance=0):\n        self.owner = owner\n        self.balance = ba...'
    `output.bits[0]`: expected '2', got '<missing>'
    `output.bits[1]`: expected '7', got '<missing>'
    `output.bits[2]`: expected '5', got '<missing>'
    `output.bits[3]`: expected '-7', got '<missing>'
    `output.bits[4]`: expected '8', got '<missing>'
    ... and 1899 more
- scenario `code_basic`:
    `output`: expected 'Detroit is cloudy, 11C', got 'Thought: Answer.\n<code>\nfinal_answer(f"Detroit is {w}")\n</code>'
    `steps[10].action_output`: expected '<missing>', got 'None'
    `steps[10].code_action`: expected '<missing>', got 'None'
    `steps[10].error.message`: expected '<missing>', got "Error in code parsing:\nexpected string or bytes-like object, got 'NoneType'\nMake sure to provide correct code blobs."
    `steps[10].error.type`: expected '<missing>', got 'AgentParsingError'
    `steps[10].is_final_answer`: expected '<missing>', got 'False'
    ... and 1741 more
- scenario `code_error_recovery`:
    `output`: expected '42', got 'Thought: Fix it.\n<code>\nfinal_answer(41 + 1)\n</code>'
    `steps[10].action_output`: expected '<missing>', got 'None'
    `steps[10].code_action`: expected '<missing>', got 'None'
    `steps[10].error.message`: expected '<missing>', got "Error in code parsing:\nexpected string or bytes-like object, got 'NoneType'\nMake sure to provide correct code blobs."
    `steps[10].error.type`: expected '<missing>', got 'AgentParsingError'
    `steps[10].is_final_answer`: expected '<missing>', got 'False'
    ... and 1740 more
- scenario `code_max_steps`:
    `steps[1].code_action`: expected "print('thinking')", got 'None'
    `steps[1].error`: expected 'None', got '<missing>'
    `steps[1].error.message`: expected '<missing>', got "Error in code parsing:\nexpected string or bytes-like object, got 'NoneType'\nMake sure to provide correct code blobs."
    `steps[1].error.type`: expected '<missing>', got 'AgentParsingError'
    `steps[1].model_output`: expected "Thought: I will run code.\n<code>\nprint('thinking')\n</code>", got 'None'
    `steps[1].observations`: expected 'Execution logs:\nthinking\nLast output from code snippet:\nNone', got 'None'
    ... and 34 more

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
    ) -> Generator[ChatMessageStreamDelta]:
        ...


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta]:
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
    ) -> Generator[ChatMessageStreamDelta]:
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
        strategy = _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
        chat_message, output_text = yield from strategy.generate(
            self,
            input_messages,
            stop_sequences,
            additional_args,
            memory_step,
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

- Both strategies return the generated `chat_message` and its content, preserving token usage and output text.
- The streaming strategy still yields each delta before returning the aggregated message.
- Parsing, execution, and their side effects remain in the original order.

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

31 tests passed before your change and fail now. The first ones:
- `tests.test_agents.TestAgent::test_additional_args_added_to_task`
```
           chat_message, output_text = yield from strategy.generate(
                self,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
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
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           cannot unpack non-iterable NoneType object

src/smolagents/agents.py:1742: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_code_nontrivial_final_answer_works`
```
           chat_message, output_text = yield from strategy.generate(
                self,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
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
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           cannot unpack non-iterable NoneType object

src/smolagents/agents.py:1742: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_fails_max_steps`
```
           chat_message, output_text = yield from strategy.generate(
                self,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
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
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           cannot unpack non-iterable NoneType object

src/smolagents/agents.py:1742: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_fake_code_agent`
```
           chat_message, output_text = yield from strategy.generate(
                self,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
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
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           cannot unpack non-iterable NoneType object

src/smolagents/agents.py:1742: AgentGenerationError
```
- `tests.test_agents.TestAgent::test_final_answer_checks`
```
           chat_message, output_text = yield from strategy.generate(
                self,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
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
>           raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
E           smolagents.utils.AgentGenerationError: Error in generating model output:
E           cannot unpack non-iterable NoneType object

src/smolagents/agents.py:1742: AgentGenerationError
```
The behavior scenarios crashed:
```
Traceback (most recent call last):
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 1724, in _step_stream
    chat_message, output_text = yield from strategy.generate(
    ^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: cannot unpack non-iterable NoneType object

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
  File "~/cis566-final/smolagents/src/smolagents/agents.py", line 1742, in _step_stream
    raise AgentGenerationError(f"Error in generating model output:\n{e}", self.logger) from e
smolagents.utils.AgentGenerationError: Error in generating model output:
cannot unpack non-iterable NoneType object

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
    ) -> Generator[ChatMessageStreamDelta]:
        ...


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        agent: "CodeAgent",
        input_messages: list,
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
    ) -> Generator[ChatMessageStreamDelta]:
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
    ) -> Generator[ChatMessageStreamDelta]:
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
        strategy = _StreamingCodeOutputStrategy() if self.stream_outputs else _NonStreamingCodeOutputStrategy()
        generation = strategy.generate(
            self,
            input_messages,
            stop_sequences,
            additional_args,
            memory_step,
        )
        try:
            while True:
                yield next(generation)
        except StopIteration as result:
            chat_message, output_text = result.value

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

- Captures each strategy’s returned `(chat_message, output_text)` from the generator’s `StopIteration.value`, while forwarding streaming deltas.
- Keeps generation errors wrapped and preserves the subsequent parsing and execution flow.