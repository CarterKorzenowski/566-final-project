### NEW MODULE CODE

```python
class _CodeOutputStrategy(ABC):
    @abstractmethod
    def generate(
        self,
        model: Model,
        input_messages: list[ChatMessage],
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
        logger: AgentLogger,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        pass


class _StreamingCodeOutputStrategy(_CodeOutputStrategy):
    def generate(
        self,
        model: Model,
        input_messages: list[ChatMessage],
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
        logger: AgentLogger,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        output_stream = model.generate_stream(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        chat_message_stream_deltas: list[ChatMessageStreamDelta] = []
        with Live("", console=logger.console, vertical_overflow="visible") as live:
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
        model: Model,
        input_messages: list[ChatMessage],
        stop_sequences: list[str],
        additional_args: dict[str, Any],
        memory_step: ActionStep,
        logger: AgentLogger,
    ) -> Generator[ChatMessageStreamDelta, None, tuple[ChatMessage, str]]:
        chat_message: ChatMessage = model.generate(
            input_messages,
            stop_sequences=stop_sequences,
            **additional_args,
        )
        memory_step.model_output_message = chat_message
        output_text = chat_message.content
        logger.log_markdown(
            content=output_text or "",
            title="Output message of the LLM:",
            level=LogLevel.DEBUG,
        )
        if False:
            yield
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

            strategy = (
                _StreamingCodeOutputStrategy()
                if self.stream_outputs
                else _NonStreamingCodeOutputStrategy()
            )
            generation = strategy.generate(
                self.model,
                input_messages,
                stop_sequences,
                additional_args,
                memory_step,
                self.logger,
            )
            for event in generation:
                yield event
            chat_message, output_text = generation.gi_frame.f_locals.get("result", (None, None)) if False else (None, None)
```

- The strategies encapsulate streaming and non-streaming model generation.
- The code above is incomplete: a generator’s return value cannot be retrieved with a `for` loop.