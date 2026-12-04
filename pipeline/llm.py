"""LLM back ends. Every back end takes a list of chat messages and returns (text, usage).

Model names on the command line:
    ollama:qwen2.5-coder:7b     a local model served by Ollama (http://localhost:11434), no key, no cost
    codex                       the Codex CLI (`codex exec`), using the login already on this machine
    codex:<model>               the same, with `-m <model>`
    gemini:gemini-2.5-flash     Google's API; needs GEMINI_API_KEY
    replay:<folder>             canned responses from files, for testing the pipeline without a model
"""

import json
import os
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path


class LLM:
    name = "llm"

    def chat(self, messages, step_id=""):
        raise NotImplementedError


def _post(url, payload, timeout):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


class Ollama(LLM):
    def __init__(self, model, num_ctx=32768, temperature=0.2, seed=566, host=None):
        self.model, self.num_ctx, self.temperature, self.seed = model, num_ctx, temperature, seed
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        if not self.host.startswith("http"):
            self.host = "http://" + self.host
        self.name = f"ollama-{model}"

    def chat(self, messages, step_id=""):
        start = time.time()
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"num_ctx": self.num_ctx, "temperature": self.temperature, "seed": self.seed},
        }
        data = _post(f"{self.host}/api/chat", payload, timeout=3600)
        usage = {
            "input_tokens": data.get("prompt_eval_count", 0),
            "output_tokens": data.get("eval_count", 0),
            "llm_seconds": round(time.time() - start, 1),
        }
        if usage["input_tokens"] >= self.num_ctx - 16:
            usage["warning"] = "prompt filled the context window and was probably truncated"
        return data["message"]["content"], usage


class Codex(LLM):
    """Runs `codex exec` in an empty folder with a read-only sandbox, so it can only answer in text."""

    def __init__(self, model=None):
        self.model = model
        self.name = "codex" + (f"-{model}" if model else "")

    def chat(self, messages, step_id=""):
        prompt = "\n\n".join(
            ("# Earlier message from you\n\n" if m["role"] == "assistant" else "") + m["content"] for m in messages
        )
        prompt += (
            "\n\nAnswer with text only. Do not run commands or try to edit files: your answer is applied "
            "automatically by a script."
        )
        start = time.time()
        with tempfile.TemporaryDirectory() as empty:
            last = Path(empty) / "last_message.txt"
            cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--json",
                   "--output-last-message", str(last)]
            if self.model:
                cmd += ["-m", self.model]
            result = subprocess.run(cmd + [prompt], cwd=empty, capture_output=True, text=True, timeout=3600)
            text = last.read_text() if last.exists() else ""
        usage = {"input_tokens": 0, "output_tokens": 0}
        for line in result.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            found = event.get("usage") or (event.get("msg") or {}).get("info", {}).get("total_token_usage")
            if isinstance(found, dict):
                usage["input_tokens"] = found.get("input_tokens", usage["input_tokens"])
                usage["output_tokens"] = found.get("output_tokens", usage["output_tokens"])
        if not usage["input_tokens"]:
            usage = {"input_tokens": len(prompt) // 4, "output_tokens": len(text) // 4, "estimated": True}
        usage["llm_seconds"] = round(time.time() - start, 1)
        if result.returncode != 0 and not text:
            raise RuntimeError(f"codex exec failed: {result.stderr[-2000:]}")
        return text, usage


class Gemini(LLM):
    def __init__(self, model, temperature=0.2):
        self.model, self.temperature = model, temperature
        self.name = f"gemini-{model}"

    def chat(self, messages, step_id=""):
        key = os.environ["GEMINI_API_KEY"]
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        start = time.time()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={key}"
        for attempt in range(4):
            try:
                data = _post(url, {"contents": contents, "generationConfig": {"temperature": self.temperature}}, 600)
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or attempt == 3:
                    raise
                time.sleep(30 * (attempt + 1))
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        meta = data.get("usageMetadata", {})
        return text, {
            "input_tokens": meta.get("promptTokenCount", 0),
            "output_tokens": meta.get("candidatesTokenCount", 0),
            "llm_seconds": round(time.time() - start, 1),
        }


class Replay(LLM):
    """Answers from files <folder>/<step_id>.md (falling back to <folder>/<step_id without attempt>.md)."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.name = "replay"

    def chat(self, messages, step_id=""):
        for candidate in (step_id, step_id.rsplit("-attempt", 1)[0]):
            path = self.folder / f"{candidate}.md"
            if path.exists():
                return path.read_text(), {"input_tokens": 0, "output_tokens": 0, "llm_seconds": 0}
        return "(no canned response)", {"input_tokens": 0, "output_tokens": 0, "llm_seconds": 0}


def make_llm(spec, temperature=0.2, num_ctx=32768, seed=566):
    kind, _, rest = spec.partition(":")
    if kind == "ollama":
        return Ollama(rest, num_ctx=num_ctx, temperature=temperature, seed=seed)
    if kind == "codex":
        return Codex(rest or None)
    if kind == "gemini":
        return Gemini(rest, temperature=temperature)
    if kind == "replay":
        return Replay(rest)
    raise SystemExit(f"Unknown model {spec!r}. Use ollama:<name>, codex, gemini:<name> or replay:<folder>.")
