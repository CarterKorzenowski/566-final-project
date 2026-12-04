"""Characterization (golden master) recorder for the two Chain of Responsibility refactorings.

Run it with the Python of a smolagents checkout. It feeds a large, fixed set of inputs to the three
functions we refactor and records exactly what comes out (the value, or the exception type and
message). Recording on the baseline and on a refactored branch and comparing the two files shows
whether the refactoring changed behavior.

    python characterize.py --out golden.json          # record
    python characterize.py --compare a.json b.json    # compare two recordings

What is recorded:
  parse_code_blobs   hand-written edge cases + 4,000 generated texts, each with 3 tag pairs (12,000+ calls)
  parse_tool_calls   hand-written messages: native calls, JSON in text, custom keys, missing pieces
  ToolCallingAgent   full agent runs whose scripted model writes tool calls as text, or not at all
  to_json_safe       60+ values of built-in, stdlib, numpy, PIL, dataclass and unsupported types,
                     including subclasses that must NOT take a fast path; plus dumps/loads round trips
  import side effects which optional modules (PIL, numpy) get imported when encoding a value
"""

import argparse
import dataclasses
import datetime as dt
import decimal
import enum
import json
import pathlib
import random
import re
import subprocess
import sys
import uuid


def outcome(fn, *args, **kwargs):
    try:
        return {"ok": fn(*args, **kwargs)}
    except BaseException as e:  # noqa: BLE001  (we record every exception, including AssertionError)
        return {"error": type(e).__name__, "msg": str(e)}


# ---------------------------------------------------------------- parse_code_blobs

TAG_PAIRS = [("<code>", "</code>"), ("```python", "```"), ("<python>", "</python>")]

HAND_CODE_CASES = [
    "",
    "   ",
    "\n",
    "Wrong blob!",
    "x = 1",
    "import numpy as np",
    "print('hi')\nprint('there')",
    "<code></code>",
    "<code>   </code>",
    "<code>\n</code>",
    "<code>x = 1</code>",
    "<code>    \ncode_a\n</code>",
    "Thought: compute\n<code>\nresult = 2 + 2\nfinal_answer(result)\n</code>",
    "<code>\nFoo\n</code>\n\n<code>\ncode_a\n</code>\n\n<code>\ncode_b\n</code>",
    "<code>a = 1",
    "a = 1</code>",
    "```python\nx = 1\n```",
    "```py\nx = 1\n```",
    "```\nx = 1\n```",
    "```python\n\n```",
    "```python\nx = 1```",
    "Here:\n```python\nimport numpy as np\n```\nand\n```py\ny = 2\n```",
    "<code></code>\n```python\nx = 1\n```",
    "<code>  </code> final answer",
    "The final answer is 42",
    "final answer",
    "Final Answer: 42",
    "answer final",
    "final_answer(42",
    "final_answer(42)",
    "def f(:\n  pass",
    "Thought: I will use the tool.",
    "<code>\nprint(1)\n</code>\n<code>\n</code>",
    "```python\nprint(1)\n```\n```python\n```",
    "Thoughts: x\n<python>\nprint(1)\n</python>",
    "<python></python>",
    "```python\n<code>x=1</code>\n```",
    "<code>```python\nx = 1\n```</code>",
    "\t",
    "# just a comment",
    "pass",
    "1 +",
    "λ = 1",
    "<code>\n" + "x = 1\n" * 50 + "</code>",
]

FRAGMENTS = [
    "<code>", "</code>", "<code>\n", "\n</code>", "```python", "```python\n", "```py\n", "```", "\n```", "\n",
    " ", "\t", "print(1)", "x = 1", "final_answer(x)", "final", "answer", "Thought: do it", "def f(:", "import math",
    "{", "}", "'", '"', "<python>", "</python>", "# c", "pass", "1 +", "Here is the code:", "y = [1, 2]", ":",
]


def generated_code_texts(n=4000, seed=566):
    rng = random.Random(seed)
    texts = []
    for _ in range(n):
        k = rng.randint(0, 8)
        texts.append("".join(rng.choice(FRAGMENTS) for _ in range(k)))
    return texts


def record_parse_code_blobs():
    from smolagents.utils import parse_code_blobs

    out = {}
    for i, text in enumerate(HAND_CODE_CASES + generated_code_texts()):
        for tags in TAG_PAIRS:
            out[f"{i}|{tags[0]}"] = {"text": text, "result": outcome(parse_code_blobs, text, tags)}
    return out


# ---------------------------------------------------------------- parse_tool_calls

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def message_snapshot(message, original):
    calls = None
    if message.tool_calls is not None:
        calls = []
        for c in message.tool_calls:
            calls.append({
                "id": UUID_RE.sub("<uuid4>", str(c.id)),
                "id_is_uuid4": bool(UUID_RE.fullmatch(str(c.id))) and uuid.UUID(str(c.id)).version == 4,
                "type": c.type,
                "name": c.function.name,
                "arguments": repr(c.function.arguments),
                "arguments_type": type(c.function.arguments).__name__,
            })
    return {
        "same_object": message is original,
        "role": repr(message.role),
        "content": message.content,
        "tool_calls": calls,
    }


def tool_call_messages():
    from smolagents.models import ChatMessage, ChatMessageToolCall, ChatMessageToolCallFunction

    def call(name, arguments, id_="call_1"):
        return ChatMessageToolCall(id=id_, type="function", function=ChatMessageToolCallFunction(name=name, arguments=arguments))

    contents = [
        None,
        "",
        "no json here",
        '{"name": "search", "arguments": {"query": "smolagents"}}',
        'Action:\n{"name": "search", "arguments": "{\\"query\\": \\"x\\"}"}',
        '{"name": "search", "arguments": "plain string"}',
        '{"name": "final_answer"}',
        '{"tool": "search", "params": {"q": 1}}',
        '{"arguments": {"q": 1}}',
        '{"name": "a", "arguments": {}}, {"name": "b", "arguments": {}}',
        '{"name": "a", "arguments": {}},\n{"name": "b"}',
        '{"name": "a", "arguments": {"n": 3}} trailing } brace',
        "{not json}",
        '[{"name": "a"}]',
        '{"name": 5, "arguments": [1, 2]}',
    ]
    natives = [
        ("none", lambda: None),
        ("empty", lambda: []),
        ("dict_args", lambda: [call("search", {"query": "x"})]),
        ("json_string_args", lambda: [call("search", '{"query": "x"}')]),
        ("plain_string_args", lambda: [call("search", "not json")]),
        ("two_calls", lambda: [call("a", "{}", "c1"), call("b", '{"k": [1, 2]}', "c2")]),
    ]
    roles = ["assistant", "user", "tool-response"]
    cases = []
    for content in contents:
        for nat_name, make in natives:
            for role in roles:
                for keys in [("name", "arguments"), ("tool", "params")]:
                    cases.append((f"{content!r}|{nat_name}|{role}|{keys}", lambda c=content, m=make, r=role: ChatMessage(role=r, content=c, tool_calls=m()), keys))
    return cases


def record_parse_tool_calls():
    from smolagents.models import Model

    out = {}
    for key, make_message, (name_key, args_key) in tool_call_messages():
        model = Model(model_id="characterize", tool_name_key=name_key, tool_arguments_key=args_key)
        message = make_message()
        native_list = message.tool_calls
        result = outcome(model.parse_tool_calls, message)
        if "ok" in result:
            snap = message_snapshot(result["ok"], message)
            snap["same_tool_calls_list"] = native_list is not None and result["ok"].tool_calls is native_list
            result = {"ok": snap}
        out[key] = result
    return out


def record_toolcalling_agent_runs():
    """Whole ToolCallingAgent runs where the model writes the tool call in its text (no native tool calls)."""
    from smolagents import LogLevel, ToolCallingAgent, tool
    from smolagents.models import ChatMessage, Model

    @tool
    def add(a: int, b: int) -> int:
        """Adds two numbers.

        Args:
            a: first number
            b: second number
        """
        return a + b

    class Scripted(Model):
        def __init__(self, replies):
            super().__init__(model_id="scripted")
            self.replies = list(replies)
            self.n = 0

        def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
            reply = self.replies[min(self.n, len(self.replies) - 1)]
            self.n += 1
            return ChatMessage(role="assistant", content=reply, tool_calls=None)

    scripts = {
        "text_tool_call_then_answer": [
            'Action: {"name": "add", "arguments": {"a": 2, "b": 3}}',
            '{"name": "final_answer", "arguments": {"answer": "5"}}',
        ],
        "string_arguments": [
            '{"name": "add", "arguments": "{\\"a\\": 1, \\"b\\": 1}"}',
            '{"name": "final_answer", "arguments": "{\\"answer\\": \\"2\\"}"}',
        ],
        "no_json_then_recover": [
            "I think the answer is 5",
            '{"name": "final_answer", "arguments": {"answer": "5"}}',
        ],
        "missing_name_key": [
            '{"tool": "add", "arguments": {"a": 1, "b": 2}}',
            '{"name": "final_answer", "arguments": {"answer": "3"}}',
        ],
        "empty_content_until_max_steps": [""],
    }
    out = {}
    for name, replies in scripts.items():
        agent = ToolCallingAgent(tools=[add], model=Scripted(replies), max_steps=3, verbosity_level=LogLevel.OFF)
        result = outcome(agent.run, "Add the numbers.")
        steps = []
        for step in agent.memory.steps[1:]:
            d = {"type": type(step).__name__}
            for attr in ("error", "observations", "is_final_answer", "action_output"):
                if hasattr(step, attr):
                    v = getattr(step, attr)
                    d[attr] = UUID_RE.sub("<uuid4>", repr(v if attr != "error" or v is None else (type(v).__name__, str(v))))
            if getattr(step, "tool_calls", None):
                d["tool_calls"] = [(c.name, repr(c.arguments)) for c in step.tool_calls]
            steps.append(d)
        out[name] = {"result": {k: repr(v) for k, v in result.items()}, "steps": steps}
    return out


# ---------------------------------------------------------------- to_json_safe


class MyInt(int):
    pass


class MyStr(str):
    pass


class MyList(list):
    pass


class MyDict(dict):
    pass


class Color(enum.IntEnum):
    RED = 1


class Shape(enum.Enum):
    SQUARE = "square"


class MyDatetime(dt.datetime):
    pass


@dataclasses.dataclass
class Point:
    x: int
    y: float


@dataclasses.dataclass
class Box:
    name: str
    corners: list
    meta: dict


class Plain:
    def __init__(self):
        self.a = 1


def probe_values():
    values = {
        "none": None, "true": True, "false": False, "int": 7, "big_int": 2**70, "float": 1.5, "nan": float("nan"),
        "inf": float("inf"), "str": "héllo", "empty_str": "",
        "list": [1, "a", None], "empty_list": [], "nested_list": [[1, [2, (3, 4)]]],
        "tuple": (1, 2), "empty_tuple": (), "nested_tuple": ((1,), [2]),
        "dict": {"a": 1, "b": [1, 2]}, "empty_dict": {}, "dict_int_keys": {1: "a", 2: "b"},
        "dict_mixed_keys": {"a": 1, 2: "b", (1, 2): "c"}, "dict_bool_key": {True: 1},
        "set": {3}, "frozenset": frozenset({"x"}), "empty_set": set(),
        "bytes": b"\x00\xffabc", "complex": 3 + 4j,
        "datetime": dt.datetime(2026, 11, 7, 12, 30, 5, 123456), "datetime_tz": dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc),
        "date": dt.date(2026, 11, 7), "time": dt.time(9, 15), "timedelta": dt.timedelta(days=2, seconds=5),
        "timezone": dt.timezone.utc, "decimal": decimal.Decimal("1.10"),
        "path": pathlib.Path("/tmp/x"), "pure_path": pathlib.PurePosixPath("a/b"),
        "dataclass": Point(1, 2.0), "nested_dataclass": Box("b", [Point(0, 0.0)], {"k": (1,)}),
        "dataclass_type": Point,
        "int_subclass": MyInt(3), "str_subclass": MyStr("s"), "list_subclass": MyList([1]), "dict_subclass": MyDict(a=1),
        "intenum": Color.RED, "enum": Shape.SQUARE, "datetime_subclass": MyDatetime(2026, 1, 1),
        "plain_object": Plain(), "function": len, "type": int, "range": range(3), "bytearray": bytearray(b"ab"),
        "list_with_bad_item": [1, Plain()], "dict_with_bad_value": {"a": Plain()},
    }
    try:
        import numpy as np

        values.update({
            "np_array": np.arange(4, dtype=np.int32).reshape(2, 2), "np_float_array": np.array([1.5, 2.5]),
            "np_int64": np.int64(5), "np_float32": np.float32(0.25), "np_bool": np.bool_(True),
            "np_matrix": np.asmatrix([[1, 2]]), "np_str": np.str_("s"), "np_complex": np.complex128(1 + 2j),
            "list_of_np": [np.int8(1), np.float64(2.0)],
        })
    except ImportError:
        pass
    try:
        import PIL.Image

        values["pil_image"] = PIL.Image.new("RGB", (2, 2), (255, 0, 0))
    except ImportError:
        pass
    return values


def record_to_json_safe():
    from smolagents.serialization import SafeSerializer

    out = {}
    for name, value in probe_values().items():
        encoded = outcome(SafeSerializer.to_json_safe, value)
        if "ok" in encoded:
            encoded = {"ok": repr(encoded["ok"]), "json": outcome(json.dumps, encoded["ok"])}
        rows = {"to_json_safe": encoded}
        for allow_pickle in (False, True):
            wire = outcome(SafeSerializer.dumps, value, allow_pickle=allow_pickle)
            row = {"dumps": wire if "error" in wire else {"ok": wire["ok"] if wire["ok"].startswith("safe:") else "pickle:<bytes>"}}
            if "ok" in wire:
                back = outcome(SafeSerializer.loads, wire["ok"], allow_pickle=allow_pickle)
                row["loads"] = {"ok": repr(back["ok"]) if "ok" in back else None, **({k: v for k, v in back.items() if k != "ok"})}
            rows[f"allow_pickle={allow_pickle}"] = row
        out[name] = rows
    return out


SIDE_EFFECT_SNIPPET = """
import sys, decimal, json
from smolagents.serialization import SafeSerializer
class Plain: pass
before = {m: m in sys.modules for m in ("PIL.Image", "numpy")}
steps = {}
for label, value in [("primitives", [1, "a", None]), ("decimal", decimal.Decimal("1")), ("plain_object", Plain())]:
    try:
        SafeSerializer.to_json_safe(value)
    except Exception as e:
        pass
    steps[label] = {m: m in sys.modules for m in ("PIL.Image", "numpy")}
print(json.dumps({"before": before, "after": steps}))
"""


def record_import_side_effects():
    proc = subprocess.run([sys.executable, "-c", SIDE_EFFECT_SNIPPET], capture_output=True, text=True, check=False)
    return {"stdout": proc.stdout.strip(), "returncode": proc.returncode}


# ---------------------------------------------------------------- main


def record():
    return {
        "parse_code_blobs": record_parse_code_blobs(),
        "parse_tool_calls": record_parse_tool_calls(),
        "toolcalling_agent_runs": record_toolcalling_agent_runs(),
        "to_json_safe": record_to_json_safe(),
        "import_side_effects": record_import_side_effects(),
    }


def compare(a_path, b_path):
    a, b = json.load(open(a_path)), json.load(open(b_path))
    total_diff = 0
    for section in a:
        sa, sb = a[section], b.get(section, {})
        keys = sorted(set(sa) | set(sb)) if isinstance(sa, dict) else []
        diffs = [k for k in keys if sa.get(k) != sb.get(k)]
        n = len(keys) if keys else 1
        if not keys and sa != sb:
            diffs = ["<whole section>"]
        total_diff += len(diffs)
        print(f"{section:24s} {n - len(diffs):6d}/{n:<6d} identical")
        for k in diffs[:10]:
            print(f"    differs: {k}\n      A: {json.dumps(sa.get(k) if keys else sa)[:300]}\n      B: {json.dumps(sb.get(k) if keys else sb)[:300]}")
    print("RESULT:", "IDENTICAL" if total_diff == 0 else f"{total_diff} DIFFERENCES")
    return 0 if total_diff == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    parser.add_argument("--compare", nargs=2)
    args = parser.parse_args()
    if args.compare:
        sys.exit(compare(*args.compare))
    import warnings

    warnings.simplefilter("ignore", FutureWarning)  # smolagents warns on every pickle fallback
    data = record()
    text = json.dumps(data, indent=1, sort_keys=True, default=repr)
    text = re.sub(r" at 0x[0-9a-fA-F]+", " at 0x?", text)  # memory addresses in reprs change every run
    with open(args.out, "w") as f:
        f.write(text)
    print({k: len(v) for k, v in data.items()})
