### NEW MODULE CODE
```python
class _CodeAgentStepCommand:
    def execute(self, agent: CodeAgent, memory_step: ActionStep) -> Generator[
        ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput
    ]:
        raise NotImplementedError


class _GenerateCodeActionCommand(_CodeAgentStepCommand):
    def execute(self, agent: CodeAgent, memory_step: ActionStep) -> tuple[str, ChatMessage]:
        input_messages = agent.write_memory_to_messages().copy()
        memory_step.model_input_messages = input_messages
        stop_sequences = ["Observation:", "Calling tools:"]
        if agent.code_block_tags[1] not in agent.code_block_tags[0]:
            stop_sequences.append(agent.code_block_tags[1])
        try:
            additional_args: dict[str, Any] = {}
            if agent._use_structured_outputs_internally:
                additional_args["response_format"] = CODEAGENT_RESPONSE_FORMAT
            if agent.stream_outputs:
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
            else:
                chat_message = agent.model.generate(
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

            if not agent._use_structured_outputs_internally:
                if output_text and not output_text.strip().endswith(agent.code_block_tags[1]):
                    output_text += agent.code_block_tags[1]
                    memory_step.model_output_message.content = output_text

            memory_step.token_usage = chat_message.token_usage
            memory_step.model_output = output_text
            return output_text, chat_message
        except Exception as e:
            raise AgentGenerationError(f"Error in generating model output:\n{e}", agent.logger) from e


class _ParseCodeActionCommand(_CodeAgentStepCommand):
    def execute(
        self,
        agent: CodeAgent,
        memory_step: ActionStep,
        output_text: str,
    ) -> str:
        try:
            if agent._use_structured_outputs_internally:
                code_action = json.loads(output_text)["code"]
                code_action = extract_code_from_text(code_action, agent.code_block_tags) or code_action
            else:
                code_action = parse_code_blobs(output_text, agent.code_block_tags)
            code_action = fix_final_answer_code(code_action)
            memory_step.code_action = code_action
            return code_action
        except Exception as e:
            error_msg = f"Error in code parsing:\n{e}\nMake sure to provide correct code blobs."
            raise AgentParsingError(error_msg, agent.logger)


class _CallPythonInterpreterCommand(_CodeAgentStepCommand):
    def execute(
        self,
        agent: CodeAgent,
        memory_step: ActionStep,
        code_action: str,
    ) -> Generator[ChatMessageStreamDelta | ToolCall | ToolOutput | ActionOutput]:
        tool_call = ToolCall(
            name="python_interpreter",
            arguments=code_action,
            id=f"call_{len(agent.memory.steps)}",
        )
        yield tool_call
        memory_step.tool_calls = [tool_call]

        agent.logger.log_code(title="Executing parsed code:", content=code_action, level=LogLevel.INFO)
        try:
            code_output = agent.python_executor(code_action)
            execution_outputs_console = []
            if len(code_output.logs) > 0:
                execution_outputs_console += [
                    Text("Execution logs:", style="bold"),
                    Text(code_output.logs),
                ]
            observation = "Execution logs:\n" + code_output.logs
        except Exception as e:
            if hasattr(agent.python_executor, "state") and "_print_outputs" in agent.python_executor.state:
                execution_logs = str(agent.python_executor.state["_print_outputs"])
                if len(execution_logs) > 0:
                    execution_outputs_console = [
                        Text("Execution logs:", style="bold"),
                        Text(execution_logs),
                    ]
                    memory_step.observations = "Execution logs:\n" + execution_logs
                    agent.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
            error_msg = str(e)
            if "Import of " in error_msg and " is not allowed" in error_msg:
                agent.logger.log(
                    "[bold red]Warning to user: Code execution failed due to an unauthorized import - Consider passing said import under `additional_authorized_imports` when initializing your CodeAgent.",
                    level=LogLevel.INFO,
                )
            raise AgentExecutionError(error_msg, agent.logger)

        truncated_output = truncate_content(str(code_output.output))
        observation += "Last output from code snippet:\n" + truncated_output
        memory_step.observations = observation

        if not code_output.is_final_answer:
            execution_outputs_console += [
                Text(
                    f"Out: {truncated_output}",
                ),
            ]
        agent.logger.log(Group(*execution_outputs_console), level=LogLevel.INFO)
        memory_step.action_output = code_output.output
        yield ActionOutput(output=code_output.output, is_final_answer=code_output.is_final_answer)


_CODE_AGENT_STEP_COMMANDS = {
    "generate": _GenerateCodeActionCommand(),
    "parse": _ParseCodeActionCommand(),
    "execute": _CallPythonInterpreterCommand(),
}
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
        output_text, _ = yield from _CODE_AGENT_STEP_COMMANDS["generate"].execute(self, memory_step)
        code_action = _CODE_AGENT_STEP_COMMANDS["parse"].execute(self, memory_step, output_text)
        yield from _CODE_AGENT_STEP_COMMANDS["execute"].execute(self, memory_step, code_action)
```

- Split generation, parsing, and execution into commands selected from a module-level dispatch table.
- Kept the original branch logic and side-effect order inside each command.