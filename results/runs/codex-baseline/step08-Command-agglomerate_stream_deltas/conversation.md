===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Command** pattern to `agglomerate_stream_deltas` in `src/smolagents/models.py`
(cyclomatic complexity 17, cognitive complexity 49, 54 lines).
Why this target was chosen: It handles token usage, content, and tool-call delta actions in separate blocks, which could be encapsulated as commands that update the accumulated message.

## How to apply Command here
- Turn each action into a command class with a single `execute(...)` method that receives what the old branch
  used (pass the original arguments explicitly; do not rely on hidden state).
- A dispatch table maps each action key to its command (instances or classes), built once at module level.
- The target function looks up the command and calls `execute`; the fallback for unknown actions is unchanged
  (same exception type and message, or same default).
- Keep the evaluation order and every side effect exactly as before.

## The function to refactor
```python
def agglomerate_stream_deltas(
    stream_deltas: list[ChatMessageStreamDelta], role: MessageRole = MessageRole.ASSISTANT
) -> ChatMessage:
    """
    Agglomerate a list of stream deltas into a single stream delta.
    """
    accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta] = {}
    accumulated_content = ""
    total_input_tokens = 0
    total_output_tokens = 0
    for stream_delta in stream_deltas:
        if stream_delta.token_usage:
            total_input_tokens += stream_delta.token_usage.input_tokens
            total_output_tokens += stream_delta.token_usage.output_tokens
        if stream_delta.content:
            accumulated_content += stream_delta.content
        if stream_delta.tool_calls:
            for tool_call_delta in stream_delta.tool_calls:  # ?ormally there should be only one call at a time
                # Extend accumulated_tool_calls list to accommodate the new tool call if needed
                if tool_call_delta.index is not None:
                    if tool_call_delta.index not in accumulated_tool_calls:
                        accumulated_tool_calls[tool_call_delta.index] = ChatMessageToolCallStreamDelta(
                            id=tool_call_delta.id,
                            type=tool_call_delta.type,
                            function=ChatMessageToolCallFunction(name="", arguments=""),
                        )
                    # Update the tool call at the specific index
                    tool_call = accumulated_tool_calls[tool_call_delta.index]
                    if tool_call_delta.id:
                        tool_call.id = tool_call_delta.id
                    if tool_call_delta.type:
                        tool_call.type = tool_call_delta.type
                    if tool_call_delta.function:
                        if tool_call_delta.function.name and len(tool_call_delta.function.name) > 0:
                            tool_call.function.name = tool_call_delta.function.name
                        if tool_call_delta.function.arguments:
                            tool_call.function.arguments += tool_call_delta.function.arguments
                else:
                    raise ValueError(f"Tool call index is not provided in tool delta: {tool_call_delta}")

    return ChatMessage(
        role=role,
        content=accumulated_content,
        tool_calls=[
            ChatMessageToolCall(
                function=ChatMessageToolCallFunction(
                    name=tool_call_stream_delta.function.name,
                    arguments=tool_call_stream_delta.function.arguments,
                ),
                id=tool_call_stream_delta.id or "",
                type="function",
            )
            for tool_call_stream_delta in accumulated_tool_calls.values()
            if tool_call_stream_delta.function
        ],
        token_usage=TokenUsage(
            input_tokens=total_input_tokens,
            output_tokens=total_output_tokens,
        ),
    )
```

## Context
Imports at the top of the file:
```python
import json
import logging
import os
import re
import uuid
import warnings
from collections.abc import Generator
from copy import deepcopy
from dataclasses import asdict, dataclass
from enum import Enum
from threading import Thread
from typing import TYPE_CHECKING, Any
from .monitoring import TokenUsage
from .tools import Tool
from .utils import RateLimiter, Retrying, _is_package_available, encode_image_base64, make_image_url, parse_json_blob
```

Where it is called (keep these calls working):
src/smolagents/agents.py:1304: Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
src/smolagents/agents.py:1307: chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
src/smolagents/agents.py:1670: Markdown(agglomerate_stream_deltas(chat_message_stream_deltas).render_as_markdown())
src/smolagents/agents.py:1673: chat_message = agglomerate_stream_deltas(chat_message_stream_deltas)
src/smolagents/gradio_ui.py:275: text = agglomerate_stream_deltas(accumulated_events).render_as_markdown()
src/smolagents/gradio_ui.py:412: text = agglomerate_stream_deltas(accumulated_events).render_as_markdown()

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `agglomerate_stream_deltas` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `agglomerate_stream_deltas` must be clearly simpler (fewer branches).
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
# the complete new version of agglomerate_stream_deltas, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
@dataclass(frozen=True)
class _TokenUsageDeltaCommand:
    def execute(
        self,
        stream_delta: ChatMessageStreamDelta,
        accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta],
        accumulated_content: str,
        total_input_tokens: int,
        total_output_tokens: int,
    ) -> tuple[dict[int, ChatMessageToolCallStreamDelta], str, int, int]:
        if stream_delta.token_usage:
            total_input_tokens += stream_delta.token_usage.input_tokens
            total_output_tokens += stream_delta.token_usage.output_tokens
        return accumulated_tool_calls, accumulated_content, total_input_tokens, total_output_tokens


@dataclass(frozen=True)
class _ContentDeltaCommand:
    def execute(
        self,
        stream_delta: ChatMessageStreamDelta,
        accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta],
        accumulated_content: str,
        total_input_tokens: int,
        total_output_tokens: int,
    ) -> tuple[dict[int, ChatMessageToolCallStreamDelta], str, int, int]:
        if stream_delta.content:
            accumulated_content += stream_delta.content
        return accumulated_tool_calls, accumulated_content, total_input_tokens, total_output_tokens


@dataclass(frozen=True)
class _ToolCallsDeltaCommand:
    def execute(
        self,
        stream_delta: ChatMessageStreamDelta,
        accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta],
        accumulated_content: str,
        total_input_tokens: int,
        total_output_tokens: int,
    ) -> tuple[dict[int, ChatMessageToolCallStreamDelta], str, int, int]:
        if stream_delta.tool_calls:
            for tool_call_delta in stream_delta.tool_calls:  # ?ormally there should be only one call at a time
                if tool_call_delta.index is not None:
                    if tool_call_delta.index not in accumulated_tool_calls:
                        accumulated_tool_calls[tool_call_delta.index] = ChatMessageToolCallStreamDelta(
                            id=tool_call_delta.id,
                            type=tool_call_delta.type,
                            function=ChatMessageToolCallFunction(name="", arguments=""),
                        )
                    tool_call = accumulated_tool_calls[tool_call_delta.index]
                    if tool_call_delta.id:
                        tool_call.id = tool_call_delta.id
                    if tool_call_delta.type:
                        tool_call.type = tool_call_delta.type
                    if tool_call_delta.function:
                        if tool_call_delta.function.name and len(tool_call_delta.function.name) > 0:
                            tool_call.function.name = tool_call_delta.function.name
                        if tool_call_delta.function.arguments:
                            tool_call.function.arguments += tool_call_delta.function.arguments
                else:
                    raise ValueError(f"Tool call index is not provided in tool delta: {tool_call_delta}")
        return accumulated_tool_calls, accumulated_content, total_input_tokens, total_output_tokens


_AGGLOMERATE_STREAM_DELTA_COMMANDS = {
    "token_usage": _TokenUsageDeltaCommand(),
    "content": _ContentDeltaCommand(),
    "tool_calls": _ToolCallsDeltaCommand(),
}
```

### NEW FUNCTION
```python
def agglomerate_stream_deltas(
    stream_deltas: list[ChatMessageStreamDelta], role: MessageRole = MessageRole.ASSISTANT
) -> ChatMessage:
    """
    Agglomerate a list of stream deltas into a single stream delta.
    """
    accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta] = {}
    accumulated_content = ""
    total_input_tokens = 0
    total_output_tokens = 0
    for stream_delta in stream_deltas:
        for action in ("token_usage", "content", "tool_calls"):
            (
                accumulated_tool_calls,
                accumulated_content,
                total_input_tokens,
                total_output_tokens,
            ) = _AGGLOMERATE_STREAM_DELTA_COMMANDS[action].execute(
                stream_delta,
                accumulated_tool_calls,
                accumulated_content,
                total_input_tokens,
                total_output_tokens,
            )

    return ChatMessage(
        role=role,
        content=accumulated_content,
        tool_calls=[
            ChatMessageToolCall(
                function=ChatMessageToolCallFunction(
                    name=tool_call_stream_delta.function.name,
                    arguments=tool_call_stream_delta.function.arguments,
                ),
                id=tool_call_stream_delta.id or "",
                type="function",
            )
            for tool_call_stream_delta in accumulated_tool_calls.values()
            if tool_call_stream_delta.function
        ],
        token_usage=TokenUsage(
            input_tokens=total_input_tokens,
            output_tokens=total_output_tokens,
        ),
    )
```

- Encapsulated token usage, content, and tool-call handling as commands.
- Added a module-level dispatch table and routed the function through it.