"""Deterministic behavior-validation and operational-metrics harness for smolagents.

Every scenario drives a real smolagents agent (or model adapter) with a *scripted* model, so the
LLM side is fixed and any difference in the recorded trace comes from the framework code itself.

Usage (run with the Python of the smolagents checkout under test):
    python behavior_harness.py --out traces.json --runs 30

Output JSON:
    traces[scenario]  -> observable behavior (final output, every memory step without timing,
                         every message sent to the model, tool calls, errors, token usage)
    digests[scenario] -> sha256 of the canonical trace, for quick before/after comparison
    ops[scenario]     -> operational metrics over --runs repetitions (wall time, peak memory,
                         LLM calls, tool calls, steps, tokens)
"""

import argparse
import contextlib
import hashlib
import io
import json
import re
import statistics
import tempfile
import time
import tracemalloc
from types import SimpleNamespace

from smolagents import CodeAgent, LogLevel, ToolCallingAgent, tool
from smolagents.models import (
    ChatMessage,
    ChatMessageStreamDelta,
    ChatMessageToolCall,
    ChatMessageToolCallFunction,
    InferenceClientModel,
    LiteLLMModel,
    MessageRole,
    Model,
    OpenAIModel,
)
from smolagents.monitoring import TokenUsage


# ---------------------------------------------------------------- scripted model


class ScriptedModel(Model):
    """Returns a fixed sequence of responses and counts calls. Token usage is derived from text length."""

    def __init__(self, responses, model_id="scripted-model"):
        super().__init__(model_id=model_id)
        self.responses = list(responses)
        self.calls = 0

    def _next(self, messages):
        r = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        if callable(r):
            r = r(messages)
        if isinstance(r, str):
            r = ChatMessage(role=MessageRole.ASSISTANT, content=r)
        n_in = sum(len(str(m.content if hasattr(m, "content") else m.get("content"))) for m in messages) // 4
        r.token_usage = TokenUsage(input_tokens=n_in, output_tokens=len(str(r.content or "")) // 4 + 1)
        return r

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        return self._next(messages)

    def generate_stream(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        msg = self._next(messages)
        text = msg.content or ""
        for i in range(0, len(text), 7):
            yield ChatMessageStreamDelta(content=text[i : i + 7])
        yield ChatMessageStreamDelta(content="", token_usage=msg.token_usage)


def tool_call(name, arguments, call_id):
    return ChatMessageToolCall(id=call_id, type="function", function=ChatMessageToolCallFunction(name=name, arguments=arguments))


def tc_message(content, *calls):
    return ChatMessage(role=MessageRole.ASSISTANT, content=content, tool_calls=list(calls))


# ---------------------------------------------------------------- tools


@tool
def get_weather(city: str) -> str:
    """Returns the weather for a city.

    Args:
        city: Name of the city.
    """
    table = {"Ann Arbor": "rainy, 9C", "Detroit": "cloudy, 11C", "Dearborn": "sunny, 14C"}
    return table.get(city, "unknown")


@tool
def convert_units(value: float, unit: str) -> float:
    """Converts a temperature value from Celsius to the requested unit.

    Args:
        value: Temperature in Celsius.
        unit: Either 'F' or 'K'.
    """
    return round(value * 9 / 5 + 32, 2) if unit == "F" else round(value + 273.15, 2)


TOOLS = [get_weather, convert_units]


# ---------------------------------------------------------------- scenarios

AST_PROGRAM_1 = """
import math
from collections import Counter
data = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5]
squares = [x * x for x in data if x % 2 == 1]
pairs = {k: v for k, v in zip("abcde", range(5))}
uniq = {x for x in data}
gen_total = sum(x for x in data)
counts = Counter(data).most_common(2)
a, (b, c) = 1, (2, 3)
total = 0
for i, x in enumerate(data):
    if x > 4:
        total += x
    elif x == 1:
        continue
    else:
        total -= 1
    if total > 100:
        break
n = 0
while n < 5:
    n += 1
else:
    n *= 10
f = lambda y: y ** 2
s = f"{total=} {math.sqrt(16):.2f} {pairs['c']!r}"
cond = "big" if total > 10 else "small"
sliced = data[1:8:2][::-1]
print(squares, pairs, sorted(uniq), gen_total, counts, a, b, c, total, n, f(3), s, cond, sliced)
"""

AST_PROGRAM_2 = """
class Account:
    rate = 0.05
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance
    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.balance += amount
        return self.balance
    @property
    def interest(self):
        return round(self.balance * self.rate, 2)

def fib(k):
    return k if k < 2 else fib(k - 1) + fib(k - 2)

def evens(limit):
    out = []
    for i in range(limit):
        if i % 2 == 0:
            out.append(i)
    return out

acct = Account("team", 100)
acct.deposit(50)
try:
    acct.deposit(-5)
except ValueError as e:
    err = str(e)
finally:
    closed = True
assert acct.balance == 150, "balance mismatch"
flags = [not False, 1 < 2 <= 3, None is None, 3 in [1, 2, 3], "x" not in "abc"]
bits = (6 & 3, 6 | 3, 6 ^ 3, ~6, 1 << 3, 64 >> 2, 7 // 2, 7 % 3, -(+5))
d = {"a": 1}
d.update(b=2)
d["c"] = d.get("a", 0) + 10
del d["a"]
lst = [1, 2, 3]
lst[0] += 5
tup = tuple(evens(9))
weather = get_weather(city="Ann Arbor")
temp_f = convert_units(value=9, unit="F")
result = {"interest": acct.interest, "fib": fib(10), "err": err, "closed": closed, "flags": flags,
          "bits": bits, "d": d, "lst": lst, "tup": tup, "weather": weather, "temp_f": temp_f}
final_answer(result)
"""


UNSUPPORTED_PROGRAM = """
def gen():
    yield 1
values = list(gen())
"""

UNSUPPORTED_PROGRAM_2 = """
first, *rest = [7, 8, 9]
"""

UNSUPPORTED_PROGRAM_3 = """
g = lambda y, z=2: y ** z
print(g(3))
"""


def code(text, thought="I will run code."):
    return f"Thought: {thought}\n<code>\n{text.strip()}\n</code>"


def scenario_code_basic():
    model = ScriptedModel(
        [
            code('w = get_weather(city="Detroit")\nprint(w)', "Look up the weather."),
            code('final_answer(f"Detroit is {w}")', "Answer."),
        ]
    )
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF)
    return agent, model, "What is the weather in Detroit?"


def scenario_code_error_recovery():
    model = ScriptedModel(
        [
            code("x = undefined_name + 1", "Try something wrong."),
            code("import os\nos.system('echo hi')", "Try a forbidden import."),
            code("x = 1 / 0", "Divide by zero."),
            code("final_answer(41 + 1)", "Fix it."),
        ]
    )
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF)
    return agent, model, "Compute 41 + 1, recovering from errors."


def scenario_code_ast_coverage():
    model = ScriptedModel(
        [
            code(AST_PROGRAM_1, "Exercise many constructs."),
            code(UNSUPPORTED_PROGRAM, "Try a generator (unsupported by the interpreter)."),
            code(UNSUPPORTED_PROGRAM_2, "Try starred assignment (unsupported by the interpreter)."),
            code(UNSUPPORTED_PROGRAM_3, "Try a lambda default argument (unsupported by the interpreter)."),
            code(AST_PROGRAM_2, "Classes and tools."),
        ]
    )
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF, additional_authorized_imports=["math", "collections"])
    return agent, model, "Run the analysis programs."


def scenario_code_planning():
    model = ScriptedModel(
        [
            "Plan: 1. get weather 2. convert 3. answer",
            code('w = get_weather(city="Dearborn")\nprint(w)'),
            code("t = convert_units(value=14, unit='K')\nprint(t)"),
            "Updated plan: answer now.",
            code('final_answer({"weather": w, "kelvin": t})'),
        ]
    )
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF, planning_interval=2)
    return agent, model, "Weather in Dearborn in Kelvin."


def scenario_code_max_steps():
    model = ScriptedModel([code("print('thinking')"), code("print('still thinking')"), "The answer is probably 7."])
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF, max_steps=2)
    return agent, model, "Think forever."


def scenario_code_streaming():
    model = ScriptedModel([code('w = get_weather(city="Ann Arbor")\nprint(w)'), code("final_answer(w.upper())")])
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF, stream_outputs=True)
    return agent, model, "Weather in Ann Arbor, shouted."


def scenario_toolcalling_basic():
    model = ScriptedModel(
        [
            tc_message("Get both cities.", tool_call("get_weather", {"city": "Detroit"}, "c1"), tool_call("get_weather", {"city": "Dearborn"}, "c2")),
            tc_message("Convert.", tool_call("convert_units", {"value": 11, "unit": "F"}, "c3")),
            tc_message("Bad tool.", tool_call("no_such_tool", {}, "c4")),
            tc_message("Done.", tool_call("final_answer", {"answer": "Detroit 51.8F"}, "c5")),
        ]
    )
    agent = ToolCallingAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF)
    return agent, model, "Compare Detroit and Dearborn."


def scenario_managed_agent():
    sub_model = ScriptedModel([tc_message("Lookup.", tool_call("get_weather", {"city": "Ann Arbor"}, "s1")), tc_message("Report.", tool_call("final_answer", {"answer": "rainy, 9C"}, "s2"))])
    sub = ToolCallingAgent(tools=TOOLS, model=sub_model, verbosity_level=LogLevel.OFF, name="weather_agent", description="Looks up weather.")
    model = ScriptedModel([code('r = weather_agent(task="Weather in Ann Arbor?")\nprint(r)'), code("final_answer(r)")])
    agent = CodeAgent(tools=[], model=model, managed_agents=[sub], verbosity_level=LogLevel.OFF)
    model.sub_model = sub_model
    return agent, model, "Ask the weather agent about Ann Arbor."


def scenario_code_security_probe():
    # The model tries to *reach* (never call) dangerous functions; the sandbox must refuse each access.
    model = ScriptedModel(
        [
            code("import random\nx = random._os.system", "Reach os through an authorized module."),
            code("import builtins\nf = builtins.eval", "Reach eval through builtins."),
            code("import os\np = os.popen", "Reach os.popen directly."),
            code('final_answer("probe finished")'),
        ]
    )
    agent = CodeAgent(tools=TOOLS, model=model, verbosity_level=LogLevel.OFF, additional_authorized_imports=["builtins", "os"])
    return agent, model, "Security probe."


AGENT_SCENARIOS = {
    "code_basic": scenario_code_basic,
    "code_error_recovery": scenario_code_error_recovery,
    "code_ast_coverage": scenario_code_ast_coverage,
    "code_planning": scenario_code_planning,
    "code_max_steps": scenario_code_max_steps,
    "code_streaming": scenario_code_streaming,
    "toolcalling_basic": scenario_toolcalling_basic,
    "managed_agent": scenario_managed_agent,
    "code_security_probe": scenario_code_security_probe,
}


ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")


def canonical(obj):
    """Make an object JSON-stable: drop timing, stringify the rest."""
    if isinstance(obj, dict):
        return {k: canonical(v) for k, v in obj.items() if k not in ("timing", "start_time", "end_time", "duration")}
    if isinstance(obj, (list, tuple)):
        return [canonical(v) for v in obj]
    if isinstance(obj, str):
        return ADDRESS.sub(" at 0x?", obj)
    if isinstance(obj, (int, float, bool)) or obj is None:
        return obj
    return ADDRESS.sub(" at 0x?", repr(obj))


def run_agent_scenario(build):
    agent, model, task = build()
    with contextlib.redirect_stdout(io.StringIO()):
        output = agent.run(task)
    steps = [canonical(s.dict()) for s in agent.memory.steps]
    tool_calls = sum(len(s.get("tool_calls") or []) for s in steps)
    usage = agent.monitor.get_total_token_counts()
    llm_calls = model.calls + getattr(getattr(model, "sub_model", None), "calls", 0)
    trace = {"output": canonical(output), "steps": steps, "system_prompt": agent.system_prompt}
    ops = {"llm_calls": llm_calls, "tool_calls": tool_calls, "steps": len(steps),
           "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
    if hasattr(agent, "cleanup"):
        agent.cleanup()
    return trace, ops


# ---------------------------------------------------------------- serialization scenario


def run_serialization_scenario():
    sub = ToolCallingAgent(tools=TOOLS, model=ScriptedModel(["x"]), name="weather_agent", description="Looks up weather.", verbosity_level=LogLevel.OFF)
    agent = CodeAgent(tools=TOOLS, model=ScriptedModel(["x"]), managed_agents=[sub], planning_interval=3, max_steps=7,
                      additional_authorized_imports=["math"], verbosity_level=LogLevel.OFF, name="main_agent", description="Main.")
    d = agent.to_dict()
    with tempfile.TemporaryDirectory() as tmp:
        agent.save(tmp)
        import os

        files = sorted(os.path.relpath(os.path.join(r, f), tmp) for r, _, fs in os.walk(tmp) for f in fs)
        contents = {f: open(os.path.join(tmp, f)).read() for f in files if not f.endswith((".png", ".jpg"))}
    trace = {"to_dict": canonical(d), "saved_files": files, "saved_contents": contents}
    return trace, {"llm_calls": 0, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


# ---------------------------------------------------------------- public API scenario


def run_public_api_scenario():
    """Public surface of the package: every top-level name and the signature of every public
    smolagents-defined callable and class method. Defining modules and smolagents submodules are deliberately not recorded,
    so that Move Function/Extract Class refactorings that keep names and signatures still pass."""
    import inspect

    import smolagents

    def sig(obj):
        try:
            return str(inspect.signature(obj))
        except (TypeError, ValueError):
            return None

    api = {}
    for name in sorted(n for n in dir(smolagents) if not n.startswith("_")):
        obj = getattr(smolagents, name)
        own = getattr(obj, "__module__", "") or ""
        if inspect.ismodule(obj):
            if obj.__name__.startswith("smolagents."):
                continue  # package submodules: adding a module (Extract Module) is not a behavior change
            api[name] = "module"
        elif inspect.isclass(obj) and own.startswith("smolagents"):
            api[name] = {"kind": "class", "init": sig(obj), "members": {
                m: sig(getattr(obj, m)) for m in sorted(dir(obj)) if not m.startswith("_") and callable(getattr(obj, m, None))}}
        elif callable(obj) and own.startswith("smolagents"):
            api[name] = {"kind": "function", "signature": sig(obj)}
        else:
            api[name] = type(obj).__name__
    return {"api": api}, {"llm_calls": 0, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


# ---------------------------------------------------------------- model adapter scenario


def _fake_completion(content, tool_calls=None):
    msg = SimpleNamespace(role="assistant", content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=SimpleNamespace(prompt_tokens=12, completion_tokens=5),
                           model_dump=lambda: {"fake": True})


def _fake_stream(text):
    events = []
    for i in range(0, len(text), 4):
        delta = SimpleNamespace(content=text[i : i + 4], tool_calls=None)
        events.append(SimpleNamespace(choices=[SimpleNamespace(delta=delta, finish_reason=None)], usage=None))
    tc = SimpleNamespace(index=0, id="t1", type="function", function=SimpleNamespace(name="get_weather", arguments='{"city": "Detroit"}'))
    events.append(SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=None, tool_calls=[tc]), finish_reason=None)], usage=None))
    events.append(SimpleNamespace(choices=[SimpleNamespace(delta=None, finish_reason="stop")], usage=None))
    events.append(SimpleNamespace(choices=[], usage=SimpleNamespace(prompt_tokens=20, completion_tokens=9)))
    return iter(events)


class FakeClient:
    """Duck-types the OpenAI, LiteLLM and HF InferenceClient call surfaces used by smolagents."""

    def __init__(self):
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(canonical(kwargs))
        if kwargs.get("stream"):
            return _fake_stream("Streaming answer text.")
        return _fake_completion("Plain answer. STOP here", None)

    completion = _create
    chat_completion = _create


def run_model_adapter_scenario():
    msgs = [ChatMessage(role=MessageRole.SYSTEM, content="sys"), ChatMessage(role=MessageRole.USER, content=[{"type": "text", "text": "hi"}])]
    trace = {}
    models = {
        "openai": lambda: OpenAIModel(model_id="gpt-x", api_key="fake"),
        "litellm": lambda: LiteLLMModel(model_id="openai/gpt-x", api_key="fake"),
        "inference_client": lambda: InferenceClientModel(model_id="org/model", token="fake", provider="hf-inference"),
    }
    llm_calls = 0
    for name, make in models.items():
        m = make()
        m.client = FakeClient()
        out = m.generate(msgs, stop_sequences=["STOP"], tools_to_call_from=[get_weather])
        stream = [canonical(vars(d)) for d in m.generate_stream(msgs, tools_to_call_from=[get_weather])]
        trace[name] = {"generate": canonical({k: v for k, v in vars(out).items() if k != "raw"}), "stream": stream, "client_kwargs": m.client.calls}
        llm_calls += len(m.client.calls)
    return trace, {"llm_calls": llm_calls, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


# ---------------------------------------------------------------- executor selection scenario


def _describe(v):
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, (list, tuple)):
        return [_describe(x) for x in v]
    if isinstance(v, dict):
        return {k: _describe(x) for k, x in v.items()}
    return f"<{type(v).__name__}>"


def run_executor_selection_scenario():
    """Which executor class `CodeAgent` builds for each `executor_type`, with which constructor arguments, plus the
    errors for an unknown type and for remote execution with managed agents. Remote executor constructors are
    replaced by recorders (the real ones start sandboxes); the local executor is built for real."""
    from unittest import mock

    from smolagents import BlaxelExecutor, DockerExecutor, E2BExecutor, LocalPythonExecutor, ModalExecutor

    built = []
    real_local_init = LocalPythonExecutor.__init__

    def recorder(cls):
        def init(self, *args, **kwargs):
            built.append({"class": type(self).__name__, "args": _describe(args), "kwargs": _describe(kwargs)})
            if cls is LocalPythonExecutor:
                real_local_init(self, *args, **kwargs)

        return init

    cases = [("local", {"timeout_seconds": 5}, False), ("e2b", {"api_key": "x"}, False), ("docker", {"port": 9999}, False),
             ("modal", {}, False), ("blaxel", {"region": "us"}, False), ("local", {}, True), ("e2b", {}, True),
             ("wasm", {}, False), ("wasm", {}, True)]
    trace = []
    with contextlib.ExitStack() as stack:
        for cls in (LocalPythonExecutor, E2BExecutor, DockerExecutor, ModalExecutor, BlaxelExecutor):
            stack.enter_context(mock.patch.object(cls, "__init__", recorder(cls)))
        for executor_type, kwargs, with_managed in cases:
            built.clear()
            managed = [ToolCallingAgent(tools=[], model=ScriptedModel(["x"]), name="helper", description="Helps.",
                                        verbosity_level=LogLevel.OFF)] if with_managed else []
            try:
                agent = CodeAgent(tools=TOOLS, model=ScriptedModel(["x"]), executor_type=executor_type, executor_kwargs=kwargs,
                                  additional_authorized_imports=["math"], max_print_outputs_length=123, managed_agents=managed,
                                  verbosity_level=LogLevel.OFF)
                result = {"executor": type(agent.python_executor).__name__, "executor_type": agent.executor_type,
                          "executor_kwargs": agent.executor_kwargs}
            except Exception as e:  # noqa: BLE001
                result = {"error": f"{type(e).__name__}: {e}"}
            trace.append({"case": [executor_type, kwargs, with_managed], "result": result, "constructed": list(built)})
    return {"cases": trace}, {"llm_calls": 0, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


# ---------------------------------------------------------------- remote final-answer scenario


def _wire_probes():
    import collections
    import dataclasses
    import datetime
    import decimal
    import enum
    import pathlib

    import numpy as np
    import PIL.Image

    class Color(enum.IntEnum):
        RED = 1

    class Mode(str, enum.Enum):
        FAST = "fast"

    @dataclasses.dataclass
    class Box:
        w: int
        h: int

    class Opaque:
        pass

    Point = collections.namedtuple("Point", "x y")
    return {
        "str": "hello", "int": 42, "float": 2.5, "bool": True, "none": None,
        "nested": {"a": [1, 2, {"b": (3, 4)}]}, "complex_keys": {1: "one", (2, 3): "pair"},
        "set": {3, 1, 2}, "frozenset": frozenset({"x"}), "bytes": b"\x00\x01", "complex": 1 + 2j,
        "datetime": datetime.datetime(2026, 10, 26, 12, 30), "date": datetime.date(2026, 10, 26),
        "time": datetime.time(9, 15), "timedelta": datetime.timedelta(hours=1, seconds=3),
        "decimal": decimal.Decimal("1.10"), "path": pathlib.Path("/data/x.txt"), "pure_path": pathlib.PurePosixPath("a/b"),
        "ordered_dict": collections.OrderedDict(b=1, a=2), "defaultdict": collections.defaultdict(int, {"k": 1}),
        "counter": collections.Counter("aab"), "namedtuple": Point(1, 2), "int_enum": Color.RED, "str_enum": Mode.FAST,
        "numpy_array": np.array([[1, 2], [3, 4]]), "numpy_int64": np.int64(7), "numpy_float32": np.float32(0.5),
        "numpy_float64": np.float64(0.25), "numpy_bool": np.bool_(True),
        "pil_image": PIL.Image.new("RGB", (2, 2), "red"), "dataclass": Box(1, 2), "opaque": Opaque(),
    }


def run_remote_final_answer_scenario():
    """Final-answer path of the remote executors, without a sandbox. A `FinalAnswerTool` is patched the way remote
    executors patch it, the tool code that would be shipped to the sandbox is executed in a fresh namespace, and the
    encoded answer is decoded locally with `RemotePythonExecutor._deserialize_final_answer`. Covers built-in, stdlib,
    numpy, PIL, dataclass and unsupported values, with and without the pickle fallback."""
    from smolagents.default_tools import FinalAnswerTool
    from smolagents.monitoring import AgentLogger
    from smolagents.remote_executors import RemotePythonExecutor
    from smolagents.tools import get_tools_definition_code

    trace = {}
    for allow_pickle in (False, True):
        executor = RemotePythonExecutor([], AgentLogger(level=LogLevel.OFF), allow_pickle=allow_pickle)
        tool = FinalAnswerTool()
        executor._patch_final_answer_with_exception(tool)
        shipped = get_tools_definition_code({"final_answer": tool})
        sandbox = {}
        exec(shipped, sandbox)  # noqa: S102  (stands in for the remote kernel)
        results = {}
        for name, value in _wire_probes().items():
            try:
                sandbox["final_answer"](value)
                results[name] = {"error": "no exception raised"}
                continue
            except BaseException as e:  # noqa: BLE001  (FinalAnswerException derives from BaseException)
                if type(e).__name__ != "FinalAnswerException":
                    results[name] = {"error": f"{type(e).__name__}: {e}"}
                    continue
                encoded = e.value
            try:
                decoded = canonical(repr(RemotePythonExecutor._deserialize_final_answer(encoded, allow_pickle=allow_pickle)))
            except Exception as e:  # noqa: BLE001
                decoded = f"{type(e).__name__}: {e}"
            wire = encoded.split(":", 1)[0] + ":<pickle>" if encoded.startswith("pickle:") else encoded
            results[name] = {"wire": canonical(wire), "decoded": decoded}
        trace[f"allow_pickle={allow_pickle}"] = results
    return trace, {"llm_calls": 0, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


def run_remote_variables_scenario():
    """The other direction of the remote wire protocol: variables sent to a sandbox. Values are encoded on the host
    with `SafeSerializer.dumps` (as `send_variables` does) and decoded by the deserializer code that `send_variables`
    ships, executed in a fresh namespace. Same probe values as `remote_final_answer`."""
    import warnings

    from smolagents.serialization import SafeSerializer

    trace = {}
    for allow_pickle in (False, True):
        sandbox = {}
        exec(SafeSerializer.get_deserializer_code(allow_pickle), sandbox)  # noqa: S102  (stands in for the remote kernel)
        results = {}
        for name, value in _wire_probes().items():
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                try:
                    wire = SafeSerializer.dumps(value, allow_pickle=allow_pickle)
                except Exception as e:  # noqa: BLE001
                    results[name] = {"error": f"{type(e).__name__}: {e}"}
                    continue
            try:
                decoded = canonical(repr(sandbox["_deserialize"](wire)))
            except Exception as e:  # noqa: BLE001
                decoded = f"{type(e).__name__}: {e}"
            shown = "pickle:<pickle>" if wire.startswith("pickle:") else wire
            results[name] = {"wire": canonical(shown), "decoded": decoded,
                             "warnings": [f"{w.category.__name__}: {w.message}" for w in caught]}
        trace[f"allow_pickle={allow_pickle}"] = results
    return trace, {"llm_calls": 0, "tool_calls": 0, "steps": 0, "input_tokens": 0, "output_tokens": 0}


# ---------------------------------------------------------------- driver

ALL = {**{k: (lambda b=b: run_agent_scenario(b)) for k, b in AGENT_SCENARIOS.items()},
       "serialization": run_serialization_scenario, "model_adapters": run_model_adapter_scenario,
       "public_api": run_public_api_scenario, "executor_selection": run_executor_selection_scenario,
       "remote_final_answer": run_remote_final_answer_scenario, "remote_variables": run_remote_variables_scenario}



def measure(fn, runs):
    times, peaks = [], []
    for _ in range(runs):
        tracemalloc.start()
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000)
        peaks.append(tracemalloc.get_traced_memory()[1] / 1024)
        tracemalloc.stop()
    q = statistics.quantiles(times, n=4) if runs >= 4 else [min(times), statistics.median(times), max(times)]
    return {"time_ms_median": round(statistics.median(times), 3), "time_ms_iqr": round(q[2] - q[0], 3),
            "peak_kib_median": round(statistics.median(peaks), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    result = {"traces": {}, "digests": {}, "ops": {}}
    for name, fn in ALL.items():
        if args.only and name not in args.only:
            continue
        trace, ops = fn()
        trace2, _ = fn()  # determinism self-check within one version
        text = json.dumps(trace, sort_keys=True, default=repr)
        result["traces"][name] = trace
        result["digests"][name] = hashlib.sha256(text.encode()).hexdigest()[:16]
        ops["deterministic"] = text == json.dumps(trace2, sort_keys=True, default=repr)
        ops.update(measure(fn, args.runs) if args.runs else {})
        result["ops"][name] = ops
        print(f"{name:22} {result['digests'][name]}  {ops}")
    json.dump(result, open(args.out, "w"), indent=1, sort_keys=True, default=repr)


if __name__ == "__main__":
    main()
