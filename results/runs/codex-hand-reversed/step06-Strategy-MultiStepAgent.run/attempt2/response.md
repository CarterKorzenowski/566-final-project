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