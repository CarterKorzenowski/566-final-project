"""The same weather task as agent_demo.py, but a real LLM writes the agent's code.

    python agent_llm.py qwen     Qwen2.5-Coder 7B on this computer, through Ollama
    python agent_llm.py codex    gpt-6-luna through the Codex CLI (needs internet and `codex login`)

demo_llm.sh runs this file with the original or the refactored smolagents.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from smolagents import CodeAgent, LiteLLMModel, LogLevel, tool
from smolagents.models import ChatMessage, MessageRole, Model

QWEN = os.environ.get("QWEN_MODEL", "qwen2.5-coder:7b")
CODEX = os.environ.get("CODEX_MODEL", "gpt-6-luna")


class CodexModel(Model):
    """Sends the conversation to `codex exec` in an empty folder with a read-only sandbox and returns its text answer."""

    def generate(self, messages, stop_sequences=None, **kwargs):
        parts = []
        for m in messages:
            text = m.content if isinstance(m.content, str) else "\n".join(c.get("text", "") for c in m.content or [])
            parts.append(f"## {getattr(m.role, 'value', m.role)}\n{text}")
        prompt = "\n\n".join(parts) + (
            "\n\nWrite only the next assistant message, in the format described above. Answer with text only: do not "
            "run commands yourself. A program runs your code and sends you the output in the next message."
        )
        with tempfile.TemporaryDirectory() as empty:
            last = Path(empty) / "answer.txt"
            cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-m", self.model_id,
                   "--output-last-message", str(last), "-"]
            result = subprocess.run(cmd, cwd=empty, input=prompt, capture_output=True, text=True, timeout=180)
            answer = last.read_text() if last.exists() else ""
        if not answer:
            raise RuntimeError(f"codex gave no answer: {result.stderr[-500:]}")
        for stop in stop_sequences or []:
            answer = answer.split(stop)[0]
        return ChatMessage(role=MessageRole.ASSISTANT, content=answer)


@tool
def get_weather(city: str) -> int:
    """Returns the temperature in a city in Celsius.

    Args:
        city: Name of the city only, without state: "Dearborn", "Detroit" or "Ann Arbor".
    """
    return {"Dearborn": 14, "Detroit": 11, "Ann Arbor": 9}[city]


if __name__ == "__main__":
    if sys.argv[1] == "codex":
        model, name = CodexModel(model_id=CODEX), f"{CODEX} (Codex)"
    else:
        model = LiteLLMModel(model_id=f"ollama_chat/{QWEN}", api_base="http://localhost:11434", num_ctx=8192,
                             temperature=0, seed=566)  # fixed settings, so that Qwen varies as little as possible
        name = f"{QWEN} (Ollama)"
    task = "Which city is the warmest: Dearborn, Detroit or Ann Arbor?"
    print("LLM: ", name, "\nTask:", task, flush=True)
    agent = CodeAgent(tools=[get_weather], model=model, verbosity_level=LogLevel.OFF, max_steps=6)
    start = time.time()
    answer = agent.run(task)
    for i, step in enumerate((s for s in agent.memory.steps if hasattr(s, "code_action")), 1):
        print(f"\nStep {i}, code the LLM wrote:\n{step.code_action}")
        print("Output:", (str(step.error) if step.error else step.observations or "").strip())
    correct = "Dearborn" in str(answer) and not any(c in str(answer) for c in ("Detroit", "Ann Arbor"))
    print(f"\nFinal answer: {answer}\nCheck: {'CORRECT' if correct else 'look at the answer'} (Dearborn is the warmest)"
          f"\nTime: {time.time() - start:.0f} s")
