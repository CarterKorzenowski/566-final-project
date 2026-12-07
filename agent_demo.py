"""Runs one real smolagents CodeAgent. The LLM's replies are scripted, so both versions get exactly the same input."""
from smolagents import CodeAgent, LogLevel, tool
from smolagents.models import ChatMessage, MessageRole, Model


class ScriptedModel(Model):
    def __init__(self, replies):
        super().__init__(model_id="scripted")
        self.replies = iter(replies)

    def generate(self, messages, **kwargs):
        return ChatMessage(role=MessageRole.ASSISTANT, content=next(self.replies))


@tool
def get_weather(city: str) -> int:
    """Returns the temperature in a city in Celsius.

    Args:
        city: Name of the city.
    """
    return {"Dearborn": 14, "Detroit": 11, "Ann Arbor": 9}[city]


REPLIES = [
    "Thought: I will look up each city.\n<code>\ntemps = {c: get_weather(c) for c in ['Dearborn', 'Detroit', 'Ann Arbor']}\n"
    "for city, t in temps.items():\n    print(f'{city}: {t} C')\n</code>",
    "Thought: Now I pick the warmest city.\n<code>\nbest = max(temps, key=lambda c: temps[c])\n"
    "final_answer(f'{best} is the warmest, {temps[best] * 9 / 5 + 32:.1f} F')\n</code>",
]
agent = CodeAgent(tools=[get_weather], model=ScriptedModel(REPLIES), verbosity_level=LogLevel.OFF)
task = "Which city is the warmest: Dearborn, Detroit or Ann Arbor?"
answer = agent.run(task)
print("Task:", task)
for i, step in enumerate((s for s in agent.memory.steps if hasattr(s, "code_action")), 1):
    print(f"\nStep {i}, code the agent ran:\n{step.code_action}")
    print("Output:", (step.observations or "").strip())
print("\nFinal answer:", answer)
