### NEW MODULE CODE
```python
class _StreamDeltaCommand(Protocol):
    def execute(self, stream_delta: ChatMessageStreamDelta, totals: dict[str, Any]) -> None: ...


class _TokenUsageCommand:
    def execute(self, stream_delta: ChatMessageStreamDelta, totals: dict[str, Any]) -> None:
        if stream_delta.token_usage:
            totals["input_tokens"] += stream_delta.token_usage.input_tokens
            totals["output_tokens"] += stream_delta.token_usage.output_tokens


class _ContentCommand:
    def execute(self, stream_delta: ChatMessageStreamDelta, totals: dict[str, Any]) -> None:
        if stream_delta.content:
            totals["content"] += stream_delta.content


class _ToolCallsCommand:
    def execute(self, stream_delta: ChatMessageStreamDelta, totals: dict[str, Any]) -> None:
        if stream_delta.tool_calls:
            for tool_call_delta in stream_delta.tool_calls:  # ?ormally there should be only one call at a time
                if tool_call_delta.index is not None:
                    if tool_call_delta.index not in totals["tool_calls"]:
                        totals["tool_calls"][tool_call_delta.index] = ChatMessageToolCallStreamDelta(
                            id=tool_call_delta.id,
                            type=tool_call_delta.type,
                            function=ChatMessageToolCallFunction(name="", arguments=""),
                        )
                    tool_call = totals["tool_calls"][tool_call_delta.index]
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


_STREAM_DELTA_COMMANDS = {
    "token_usage": _TokenUsageCommand(),
    "content": _ContentCommand(),
    "tool_calls": _ToolCallsCommand(),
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
    totals: dict[str, Any] = {
        "tool_calls": {},
        "content": "",
        "input_tokens": 0,
        "output_tokens": 0,
    }
    for stream_delta in stream_deltas:
        for command in _STREAM_DELTA_COMMANDS.values():
            command.execute(stream_delta, totals)

    return ChatMessage(
        role=role,
        content=totals["content"],
        tool_calls=[
            ChatMessageToolCall(
                function=ChatMessageToolCallFunction(
                    name=tool_call_stream_delta.function.name,
                    arguments=tool_call_stream_delta.function.arguments,
                ),
                id=tool_call_stream_delta.id or "",
                type="function",
            )
            for tool_call_stream_delta in totals["tool_calls"].values()
            if tool_call_stream_delta.function
        ],
        token_usage=TokenUsage(
            input_tokens=totals["input_tokens"],
            output_tokens=totals["output_tokens"],
        ),
    )
```

- Encapsulated token usage, content, and tool-call updates in command classes.
- Added a module-level command dispatch table and routed each delta through it.