### NEW MODULE CODE
```python
@dataclass
class _StreamDeltaAccumulator:
    accumulated_tool_calls: dict[int, ChatMessageToolCallStreamDelta]
    accumulated_content: str
    total_input_tokens: int
    total_output_tokens: int


class _TokenUsageDeltaCommand:
    def execute(self, accumulator: _StreamDeltaAccumulator, stream_delta: ChatMessageStreamDelta) -> None:
        if stream_delta.token_usage:
            accumulator.total_input_tokens += stream_delta.token_usage.input_tokens
            accumulator.total_output_tokens += stream_delta.token_usage.output_tokens


class _ContentDeltaCommand:
    def execute(self, accumulator: _StreamDeltaAccumulator, stream_delta: ChatMessageStreamDelta) -> None:
        if stream_delta.content:
            accumulator.accumulated_content += stream_delta.content


class _ToolCallsDeltaCommand:
    def execute(self, accumulator: _StreamDeltaAccumulator, stream_delta: ChatMessageStreamDelta) -> None:
        if stream_delta.tool_calls:
            for tool_call_delta in stream_delta.tool_calls:  # ?ormally there should be only one call at a time
                # Extend accumulated_tool_calls list to accommodate the new tool call if needed
                if tool_call_delta.index is not None:
                    if tool_call_delta.index not in accumulator.accumulated_tool_calls:
                        accumulator.accumulated_tool_calls[tool_call_delta.index] = ChatMessageToolCallStreamDelta(
                            id=tool_call_delta.id,
                            type=tool_call_delta.type,
                            function=ChatMessageToolCallFunction(name="", arguments=""),
                        )
                    # Update the tool call at the specific index
                    tool_call = accumulator.accumulated_tool_calls[tool_call_delta.index]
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


_STREAM_DELTA_COMMANDS = (
    _TokenUsageDeltaCommand(),
    _ContentDeltaCommand(),
    _ToolCallsDeltaCommand(),
)
```

### NEW FUNCTION
```python
def agglomerate_stream_deltas(
    stream_deltas: list[ChatMessageStreamDelta], role: MessageRole = MessageRole.ASSISTANT
) -> ChatMessage:
    """
    Agglomerate a list of stream deltas into a single stream delta.
    """
    accumulator = _StreamDeltaAccumulator(
        accumulated_tool_calls={},
        accumulated_content="",
        total_input_tokens=0,
        total_output_tokens=0,
    )
    for stream_delta in stream_deltas:
        for command in _STREAM_DELTA_COMMANDS:
            command.execute(accumulator, stream_delta)

    return ChatMessage(
        role=role,
        content=accumulator.accumulated_content,
        tool_calls=[
            ChatMessageToolCall(
                function=ChatMessageToolCallFunction(
                    name=tool_call_stream_delta.function.name,
                    arguments=tool_call_stream_delta.function.arguments,
                ),
                id=tool_call_stream_delta.id or "",
                type="function",
            )
            for tool_call_stream_delta in accumulator.accumulated_tool_calls.values()
            if tool_call_stream_delta.function
        ],
        token_usage=TokenUsage(
            input_tokens=accumulator.total_input_tokens,
            output_tokens=accumulator.total_output_tokens,
        ),
    )
```

- Encapsulated token usage, content, and tool call handling in separate command classes.
- Applied the commands in the original order for each stream delta.
- Preserved the tool-call validation error and final message construction.