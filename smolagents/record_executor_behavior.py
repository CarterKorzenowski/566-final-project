import json
import sys
from contextlib import ExitStack
from unittest.mock import patch

from smolagents import CodeAgent
from smolagents.local_python_executor import LocalPythonExecutor
from smolagents.remote_executors import BlaxelExecutor, DockerExecutor, E2BExecutor, ModalExecutor

LOGGER = object()
CLASSES = {
    "LocalPythonExecutor": LocalPythonExecutor,
    "BlaxelExecutor": BlaxelExecutor,
    "DockerExecutor": DockerExecutor,
    "E2BExecutor": E2BExecutor,
    "ModalExecutor": ModalExecutor,
}
calls = []


def make_fake(name):
    def fake_init(self, *args, **kwargs):
        shown = ["LOGGER" if a is LOGGER else a for a in args]
        calls.append({"class": name, "args": shown, "kwargs": kwargs})

    return fake_init


records = []
with ExitStack() as stack:
    for name, cls in CLASSES.items():
        stack.enter_context(patch.object(cls, "__init__", make_fake(name)))

    for etype in ["local", "e2b", "docker", "modal", "blaxel", "bogus", "", None]:
        for managed in [{}, {"helper": "x"}]:
            for kw in [{}, {"foo": 1}, {"max_print_outputs_length": 5}]:
                agent = CodeAgent.__new__(CodeAgent)
                agent.executor_type = etype
                agent.additional_authorized_imports = ["numpy"]
                agent.logger = LOGGER
                agent.max_print_outputs_length = 123
                agent.executor_kwargs = kw
                agent.managed_agents = managed
                calls.clear()
                case = {"type": etype, "managed": bool(managed), "kwargs": kw}
                try:
                    result = agent.create_python_executor()
                    case["result"] = {"ok": True, "class": type(result).__name__}
                except Exception as e:
                    case["result"] = {"ok": False, "error": type(e).__name__, "msg": str(e)}
                case["calls"] = list(calls)
                records.append(case)

with open(sys.argv[1], "w") as f:
    json.dump(records, f, indent=1, default=repr)
print(f"recorded {len(records)} cases to {sys.argv[1]}")