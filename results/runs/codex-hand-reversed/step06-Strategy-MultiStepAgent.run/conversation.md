===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `MultiStepAgent.run` in `src/smolagents/agents.py`
(cyclomatic complexity 16, cognitive complexity 26, 68 lines).
Why this target was chosen: It selects streaming or non-streaming execution from the stream setting, so those execution paths can be represented as interchangeable strategies.

## How to apply Strategy here
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.

## The function to refactor
```python
    def run(
        self,
        task: str,
        stream: bool = False,
        reset: bool = True,
        images: list["PIL.Image.Image"] | None = None,
        additional_args: dict | None = None,
        max_steps: int | None = None,
        return_full_result: bool | None = None,
    ) -> Any | RunResult:
        """
        Run the agent for the given task.

        Args:
            task (`str`): Task to perform.
            stream (`bool`): Whether to run in streaming mode.
                If `True`, returns a generator that yields each step as it is executed. You must iterate over this generator to process the individual steps (e.g., using a for loop or `next()`).
                If `False`, executes all steps internally and returns only the final answer after completion.
            reset (`bool`): Whether to reset the conversation or keep it going from previous run.
            images (`list[PIL.Image.Image]`, *optional*): Image(s) objects.
            additional_args (`dict`, *optional*): Any other variables that you want to pass to the agent run, for instance images or dataframes. Give them clear names!
            max_steps (`int`, *optional*): Maximum number of steps the agent can take to solve the task. if not provided, will use the agent's default value.
            return_full_result (`bool`, *optional*): Whether to return the full [`RunResult`] object or just the final answer output.
                If `None` (default), the agent's `self.return_full_result` setting is used.

        Example:
        ```py
        from smolagents import CodeAgent
        agent = CodeAgent(tools=[])
        agent.run("What is the result of 2 power 3.7384?")
        ```
        """
        max_steps = max_steps or self.max_steps
        self.task = task
        self.interrupt_switch = False
        if additional_args:
            self.state.update(additional_args)
            self.task += f"""
You have been provided with these additional arguments, that you can access directly using the keys as variables:
{str(additional_args)}."""

        self.memory.system_prompt = SystemPromptStep(system_prompt=self.system_prompt)
        if reset:
            self.memory.reset()
            self.monitor.reset()

        self.logger.log_task(
            content=self.task.strip(),
            subtitle=f"{type(self.model).__name__} - {(self.model.model_id if hasattr(self.model, 'model_id') else '')}",
            level=LogLevel.INFO,
            title=self.name if hasattr(self, "name") else None,
        )
        self.memory.steps.append(TaskStep(task=self.task, task_images=images))

        if getattr(self, "python_executor", None):
            self.python_executor.send_variables(variables=self.state)
            self.python_executor.send_tools({**self.tools, **self.managed_agents})

        if stream:
            # The steps are returned as they are executed through a generator to iterate on.
            return self._run_stream(task=self.task, max_steps=max_steps, images=images)

        run_start_time = time.time()
        steps = list(self._run_stream(task=self.task, max_steps=max_steps, images=images))

        # Outputs are returned only at the end. We only look at the last step.
        assert isinstance(steps[-1], FinalAnswerStep)
        output = steps[-1].output

        return_full_result = return_full_result if return_full_result is not None else self.return_full_result
        if return_full_result:
            total_input_tokens = 0
            total_output_tokens = 0
            correct_token_usage = True
            for step in self.memory.steps:
                if isinstance(step, (ActionStep, PlanningStep)):
                    if step.token_usage is None:
                        correct_token_usage = False
                        break
                    else:
                        total_input_tokens += step.token_usage.input_tokens
                        total_output_tokens += step.token_usage.output_tokens
            if correct_token_usage:
                token_usage = TokenUsage(input_tokens=total_input_tokens, output_tokens=total_output_tokens)
            else:
                token_usage = None

            if self.memory.steps and isinstance(getattr(self.memory.steps[-1], "error", None), AgentMaxStepsError):
                state = "max_steps_error"
            else:
                state = "success"

            step_dicts = self.memory.get_full_steps()

            return RunResult(
                output=output,
                token_usage=token_usage,
                steps=step_dicts,
                timing=Timing(start_time=run_start_time, end_time=time.time()),
                state=state,
            )

        return output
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
from . import code_output_format as _code_output_format
from . import executor_factory as _executor_factory
from .agent_types import AgentAudio, AgentImage, handle_agent_output_types
from .default_tools import TOOL_MAPPING, FinalAnswerTool
from .local_python_executor import BASE_BUILTIN_MODULES, PythonExecutor, fix_final_answer_code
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
    CODEAGENT_RESPONSE_FORMAT,  # noqa: F401 (still re-exported by `from .agents import *`)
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
    extract_code_from_text,  # noqa: F401 (still re-exported)
    is_valid_name,
    make_init_file,
    parse_code_blobs,  # noqa: F401 (still re-exported)
    truncate_content,
)
```

The function is a method of this class:
```python
class MultiStepAgent(ABC):
    # methods: __init__, system_prompt, system_prompt, _validate_name, _setup_managed_agents, _setup_tools, _validate_tools_and_managed_agents, _setup_step_callbacks, run, _run_stream, _validate_final_answer, _finalize_step, _handle_max_steps_reached, _generate_planning_step, initialize_system_prompt, interrupt, write_memory_to_messages, _step_stream, step, extract_action, provide_final_answer, visualize, replay, __call__, save, to_dict, from_dict, from_hub, from_folder, push_to_hub
```

Where it is called (keep these calls working):
src/smolagents/agents.py:466: agent.run("What is the result of 2 power 3.7384?")
src/smolagents/agents.py:877: result = self.run(full_task, **kwargs)
src/smolagents/cli.py:259: agent.run(prompt)
src/smolagents/default_tools.py:573: >>> agent.run("Python_(programming_language)")
src/smolagents/gradio_ui.py:262: for event in agent.run(
src/smolagents/gradio_ui.py:388: for event in self.agent.run(
src/smolagents/models.py:1523: >>> agent.run("How many seconds would it take for a leopard at full speed to run through Pont des Arts?")
src/smolagents/remote_executors.py:666: self.container = self.client.containers.run(self.image_name, **container_kwargs)
src/smolagents/tools.py:789: return self.langchain_tool.run(tool_input)
src/smolagents/tools.py:939: >>> agent.run("Please draw me a picture of rivers and lakes.")
src/smolagents/tools.py:1007: >>>     agent.run("Please find a remedy for hangover.")
src/smolagents/tools.py:1014: >>>     agent.run("Please find a remedy for hangover.")
src/smolagents/tools.py:1021: >>>     agent.run("Please find a remedy for hangover.")
src/smolagents/vision_web_browser.py:237: agent.run(prompt + helium_instructions)

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `run` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `run` must be clearly simpler (fewer branches).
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
# the complete new version of run, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _RunStrategy(ABC):
    @abstractmethod
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        pass


class _StreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        # The steps are returned as they are executed through a generator to iterate on.
        return agent._run_stream(task=task, max_steps=max_steps, images=images)


class _NonStreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        run_start_time = time.time()
        steps = list(agent._run_stream(task=task, max_steps=max_steps, images=images))

        # Outputs are returned only at the end. We only look at the last step.
        assert isinstance(steps[-1], FinalAnswerStep)
        output = steps[-1].output

        return_full_result = return_full_result if return_full_result is not None else agent.return_full_result
        if return_full_result:
            total_input_tokens = 0
            total_output_tokens = 0
            correct_token_usage = True
            for step in agent.memory.steps:
                if isinstance(step, (ActionStep, PlanningStep)):
                    if step.token_usage is None:
                        correct_token_usage = False
                        break
                    else:
                        total_input_tokens += step.token_usage.input_tokens
                        total_output_tokens += step.token_usage.output_tokens
            if correct_token_usage:
                token_usage = TokenUsage(input_tokens=total_input_tokens, output_tokens=total_output_tokens)
            else:
                token_usage = None

            if agent.memory.steps and isinstance(getattr(agent.memory.steps[-1], "error", None), AgentMaxStepsError):
                state = "max_steps_error"
            else:
                state = "success"

            step_dicts = agent.memory.get_full_steps()

            return RunResult(
                output=output,
                token_usage=token_usage,
                steps=step_dicts,
                timing=Timing(start_time=run_start_time, end_time=time.time()),
                state=state,
            )

        return output
```

### NEW FUNCTION
```python
def run(
    self,
    task: str,
    stream: bool = False,
    reset: bool = True,
    images: list["PIL.Image.Image"] | None = None,
    additional_args: dict | None = None,
    max_steps: int | None = None,
    return_full_result: bool | None = None,
) -> Any | RunResult:
    """
    Run the agent for the given task.

    Args:
        task (`str`): Task to perform.
        stream (`bool`): Whether to run in streaming mode.
            If `True`, returns a generator that yields each step as it is executed. You must iterate over this generator to process the individual steps (e.g., using a for loop or `next()`).
            If `False`, executes all steps internally and returns only the final answer after completion.
        reset (`bool`): Whether to reset the conversation or keep it going from previous run.
        images (`list[PIL.Image.Image]`, *optional*): Image(s) objects.
        additional_args (`dict`, *optional*): Any other variables that you want to pass to the agent run, for instance images or dataframes. Give them clear names!
        max_steps (`int`, *optional*): Maximum number of steps the agent can take to solve the task. if not provided, will use the agent's default value.
        return_full_result (`bool`, *optional*): Whether to return the full [`RunResult`] object or just the final answer output.
            If `None` (default), the agent's `self.return_full_result` setting is used.

    Example:
    ```py
    from smolagents import CodeAgent
    agent = CodeAgent(tools=[])
    agent.run("What is the result of 2 power 3.7384?")
    ```
    """
    max_steps = max_steps or self.max_steps
    self.task = task
    self.interrupt_switch = False
    if additional_args:
        self.state.update(additional_args)
        self.task += f"""
You have been provided with these additional arguments, that you can access directly using the keys as variables:
{str(additional_args)}."""

    self.memory.system_prompt = SystemPromptStep(system_prompt=self.system_prompt)
    if reset:
        self.memory.reset()
        self.monitor.reset()

    self.logger.log_task(
        content=self.task.strip(),
        subtitle=f"{type(self.model).__name__} - {(self.model.model_id if hasattr(self.model, 'model_id') else '')}",
        level=LogLevel.INFO,
        title=self.name if hasattr(self, "name") else None,
    )
    self.memory.steps.append(TaskStep(task=self.task, task_images=images))

    if getattr(self, "python_executor", None):
        self.python_executor.send_variables(variables=self.state)
        self.python_executor.send_tools({**self.tools, **self.managed_agents})

    strategy = _StreamingRunStrategy() if stream else _NonStreamingRunStrategy()
    return strategy.execute(
        self,
        task=self.task,
        max_steps=max_steps,
        images=images,
        return_full_result=return_full_result,
    )
```

- Added one strategy class for each execution mode and a shared interface.
- Kept setup and side effects in `run` in their original order.
- Delegated the selected mode’s execution and result handling to its strategy.

===== user =====

Your code has a syntax error: unterminated triple-quoted string literal (detected at line 26) (line 11 of the block)

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
class _RunStrategy(ABC):
    @abstractmethod
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        pass


class _StreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        # The steps are returned as they are executed through a generator to iterate on.
        return agent._run_stream(task=task, max_steps=max_steps, images=images)


class _NonStreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        run_start_time = time.time()
        steps = list(agent._run_stream(task=task, max_steps=max_steps, images=images))

        # Outputs are returned only at the end. We only look at the last step.
        assert isinstance(steps[-1], FinalAnswerStep)
        output = steps[-1].output

        return_full_result = return_full_result if return_full_result is not None else agent.return_full_result
        if return_full_result:
            total_input_tokens = 0
            total_output_tokens = 0
            correct_token_usage = True
            for step in agent.memory.steps:
                if isinstance(step, (ActionStep, PlanningStep)):
                    if step.token_usage is None:
                        correct_token_usage = False
                        break
                    else:
                        total_input_tokens += step.token_usage.input_tokens
                        total_output_tokens += step.token_usage.output_tokens
            if correct_token_usage:
                token_usage = TokenUsage(input_tokens=total_input_tokens, output_tokens=total_output_tokens)
            else:
                token_usage = None

            if agent.memory.steps and isinstance(getattr(agent.memory.steps[-1], "error", None), AgentMaxStepsError):
                state = "max_steps_error"
            else:
                state = "success"

            step_dicts = agent.memory.get_full_steps()

            return RunResult(
                output=output,
                token_usage=token_usage,
                steps=step_dicts,
                timing=Timing(start_time=run_start_time, end_time=time.time()),
                state=state,
            )

        return output
```

### NEW FUNCTION
```python
def run(
    self,
    task: str,
    stream: bool = False,
    reset: bool = True,
    images: list["PIL.Image.Image"] | None = None,
    additional_args: dict | None = None,
    max_steps: int | None = None,
    return_full_result: bool | None = None,
) -> Any | RunResult:
    """
    Run the agent for the given task.

    Args:
        task (`str`): Task to perform.
        stream (`bool`): Whether to run in streaming mode.
            If `True`, returns a generator that yields each step as it is executed. You must iterate over this generator to process the individual steps (e.g., using a for loop or `next()`).
            If `False`, executes all steps internally and returns only the final answer after completion.
        reset (`bool`): Whether to reset the conversation or keep it going from previous run.
        images (`list[PIL.Image.Image]`, *optional*): Image(s) objects.
        additional_args (`dict`, *optional*): Any other variables that you want to pass to the agent run, for instance images or dataframes. Give them clear names!
        max_steps (`int`, *optional*): Maximum number of steps the agent can take to solve the task. if not provided, will use the agent's default value.
        return_full_result (`bool`, *optional*): Whether to return the full [`RunResult`] object or just the final answer output.
            If `None` (default), the agent's `self.return_full_result` setting is used.

    Example:
    ```py
    from smolagents import CodeAgent
    agent = CodeAgent(tools=[])
    agent.run("What is the result of 2 power 3.7384?")
    ```
    """
    max_steps = max_steps or self.max_steps
    self.task = task
    self.interrupt_switch = False
    if additional_args:
        self.state.update(additional_args)
        self.task += f"""
You have been provided with these additional arguments, that you can access directly using the keys as variables:
{str(additional_args)}."""

    self.memory.system_prompt = SystemPromptStep(system_prompt=self.system_prompt)
    if reset:
        self.memory.reset()
        self.monitor.reset()

    self.logger.log_task(
        content=self.task.strip(),
        subtitle=f"{type(self.model).__name__} - {(self.model.model_id if hasattr(self.model, 'model_id') else '')}",
        level=LogLevel.INFO,
        title=self.name if hasattr(self, "name") else None,
    )
    self.memory.steps.append(TaskStep(task=self.task, task_images=images))

    if getattr(self, "python_executor", None):
        self.python_executor.send_variables(variables=self.state)
        self.python_executor.send_tools({**self.tools, **self.managed_agents})

    strategy = _StreamingRunStrategy() if stream else _NonStreamingRunStrategy()
    return strategy.execute(
        self,
        task=self.task,
        max_steps=max_steps,
        images=images,
        return_full_result=return_full_result,
    )
```

- Added streaming and non-streaming execution strategies behind a shared interface.
- Kept setup, logging, memory updates, and executor calls in their original order.
- `run` selects the strategy from `stream` and delegates execution.

===== user =====

Your code has a syntax error: unterminated triple-quoted string literal (detected at line 26) (line 11 of the block)

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
class _RunStrategy(ABC):
    @abstractmethod
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        pass


class _StreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        # The steps are returned as they are executed through a generator to iterate on.
        return agent._run_stream(task=task, max_steps=max_steps, images=images)


class _NonStreamingRunStrategy(_RunStrategy):
    def execute(
        self,
        agent: "MultiStepAgent",
        task: str,
        max_steps: int,
        images: list["PIL.Image.Image"] | None,
        return_full_result: bool | None,
    ) -> Any | RunResult:
        run_start_time = time.time()
        steps = list(agent._run_stream(task=task, max_steps=max_steps, images=images))

        # Outputs are returned only at the end. We only look at the last step.
        assert isinstance(steps[-1], FinalAnswerStep)
        output = steps[-1].output

        return_full_result = return_full_result if return_full_result is not None else agent.return_full_result
        if return_full_result:
            total_input_tokens = 0
            total_output_tokens = 0
            correct_token_usage = True
            for step in agent.memory.steps:
                if isinstance(step, (ActionStep, PlanningStep)):
                    if step.token_usage is None:
                        correct_token_usage = False
                        break
                    else:
                        total_input_tokens += step.token_usage.input_tokens
                        total_output_tokens += step.token_usage.output_tokens
            if correct_token_usage:
                token_usage = TokenUsage(input_tokens=total_input_tokens, output_tokens=total_output_tokens)
            else:
                token_usage = None

            if agent.memory.steps and isinstance(getattr(agent.memory.steps[-1], "error", None), AgentMaxStepsError):
                state = "max_steps_error"
            else:
                state = "success"

            step_dicts = agent.memory.get_full_steps()

            return RunResult(
                output=output,
                token_usage=token_usage,
                steps=step_dicts,
                timing=Timing(start_time=run_start_time, end_time=time.time()),
                state=state,
            )

        return output
```

### NEW FUNCTION
```python
def run(
    self,
    task: str,
    stream: bool = False,
    reset: bool = True,
    images: list["PIL.Image.Image"] | None = None,
    additional_args: dict | None = None,
    max_steps: int | None = None,
    return_full_result: bool | None = None,
) -> Any | RunResult:
    """
    Run the agent for the given task.

    Args:
        task (`str`): Task to perform.
        stream (`bool`): Whether to run in streaming mode.
            If `True`, returns a generator that yields each step as it is executed. You must iterate over this generator to process the individual steps (e.g., using a for loop or `next()`).
            If `False`, executes all steps internally and returns only the final answer after completion.
        reset (`bool`): Whether to reset the conversation or keep it going from previous run.
        images (`list[PIL.Image.Image]`, *optional*): Image(s) objects.
        additional_args (`dict`, *optional*): Any other variables that you want to pass to the agent run, for instance images or dataframes. Give them clear names!
        max_steps (`int`, *optional*): Maximum number of steps the agent can take to solve the task. if not provided, will use the agent's default value.
        return_full_result (`bool`, *optional*): Whether to return the full [`RunResult`] object or just the final answer output.
            If `None` (default), the agent's `self.return_full_result` setting is used.

    Example:
    ```py
    from smolagents import CodeAgent
    agent = CodeAgent(tools=[])
    agent.run("What is the result of 2 power 3.7384?")
    ```
    """
    max_steps = max_steps or self.max_steps
    self.task = task
    self.interrupt_switch = False
    if additional_args:
        self.state.update(additional_args)
        self.task += f"""
You have been provided with these additional arguments, that you can access directly using the keys as variables:
{str(additional_args)}."""

    self.memory.system_prompt = SystemPromptStep(system_prompt=self.system_prompt)
    if reset:
        self.memory.reset()
        self.monitor.reset()

    self.logger.log_task(
        content=self.task.strip(),
        subtitle=f"{type(self.model).__name__} - {(self.model.model_id if hasattr(self.model, 'model_id') else '')}",
        level=LogLevel.INFO,
        title=self.name if hasattr(self, "name") else None,
    )
    self.memory.steps.append(TaskStep(task=self.task, task_images=images))

    if getattr(self, "python_executor", None):
        self.python_executor.send_variables(variables=self.state)
        self.python_executor.send_tools({**self.tools, **self.managed_agents})

    strategy = _StreamingRunStrategy() if stream else _NonStreamingRunStrategy()
    return strategy.execute(
        self,
        task=self.task,
        max_steps=max_steps,
        images=images,
        return_full_result=return_full_result,
    )
```

- Added separate strategies for streaming and non-streaming execution.
- Preserved the setup and side-effect order in `run`.
- Delegated execution and result construction to the selected strategy.