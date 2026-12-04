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