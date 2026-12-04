"""Targeted tests for the edge cases that the LLM itself listed as risks in its R1-R5 responses.

Every test pins the behavior of the baseline (smolagents v1.26.0, 96f33fa). Run the file against each version: a
failure means that version behaves differently from the baseline on that edge case.

Markers:
    r1 ... r5   the refactoring whose risk list the test comes from
    public      behavior reachable through the public API (calls, return values, exceptions, top-level names)
    seam        internal access points: module attributes and `unittest.mock.patch` targets inside smolagents modules

The risk each test checks is quoted from the response file in its docstring.
"""

import ast
import builtins
import collections
import datetime
import decimal
import enum
import json
import pathlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest


GOLDEN = json.loads((Path(__file__).parent / "golden_namespaces.json").read_text())


# --------------------------------------------------------------------------------------------------------------------
# R1: shared response/stream translation in the OpenAI-compatible model adapters
# --------------------------------------------------------------------------------------------------------------------


def _make_model(name, model_id="test-model"):
    from smolagents import models

    if name == "OpenAIModel":
        model = models.OpenAIModel(model_id=model_id, api_key="test")
    elif name == "AzureOpenAIModel":
        model = models.AzureOpenAIModel(
            model_id=model_id, azure_endpoint="https://example.invalid", api_key="test", api_version="2024-02-01"
        )
    elif name == "LiteLLMModel":
        model = models.LiteLLMModel(model_id=model_id, api_key="test")
    elif name == "LiteLLMRouterModel":
        model = models.LiteLLMRouterModel(
            model_id=model_id,
            model_list=[{"model_name": model_id, "litellm_params": {"model": f"openai/{model_id}", "api_key": "t"}}],
        )
    elif name == "InferenceClientModel":
        model = models.InferenceClientModel(model_id=model_id, token="test")
    else:
        raise ValueError(name)
    model.client = MagicMock()
    return model


def _call_target(model_name, client, stream):
    """The client method each adapter calls (from the baseline source)."""
    if model_name in ("LiteLLMModel", "LiteLLMRouterModel"):
        return client.completion
    if model_name == "InferenceClientModel" and not stream:
        return client.chat_completion
    return client.chat.completions.create


def _completion(content="Hello STOP tail"):
    message = SimpleNamespace(content=content, role="assistant", tool_calls=None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message)],
        usage=SimpleNamespace(prompt_tokens=3, completion_tokens=5),
        model_dump=dict,
    )


def _delta_event(content, usage=None, with_usage_attribute=True):
    event = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=content, tool_calls=None), finish_reason=None)]
    )
    if with_usage_attribute:
        event.usage = usage
    return event


ADAPTERS = ["OpenAIModel", "AzureOpenAIModel", "LiteLLMModel", "LiteLLMRouterModel", "InferenceClientModel"]
MESSAGES = [{"role": "user", "content": [{"type": "text", "text": "hi"}]}]


@pytest.mark.r1
@pytest.mark.public
@pytest.mark.parametrize("model_name", ADAPTERS)
def test_r1_generate_stream_is_lazy(model_name):
    """R1 risk 1: "generate_stream is still a generator function, so rate limiting and the API call still happen on
    the first next(), as before." """
    model = _make_model(model_name)
    with patch.object(model, "_apply_rate_limit") as rate_limit:
        stream = model.generate_stream(MESSAGES)
        assert not rate_limit.called
        assert not _call_target(model_name, model.client, stream=True).called
        _call_target(model_name, model.client, stream=True).return_value = iter([_delta_event("a")])
        assert [d.content for d in stream] == ["a"]
        assert rate_limit.call_count == 1


@pytest.mark.r1
@pytest.mark.public
@pytest.mark.parametrize("model_name", ADAPTERS)
def test_r1_call_targets_and_translation(model_name):
    """R1 risk 3: "Call targets and kwargs are unchanged, including InferenceClientModel using chat_completion for
    non-streaming calls and chat.completions.create for streaming." Also pins the translated message, with a model
    that does not support the `stop` parameter, so the stop sequence is applied client-side."""
    model = _make_model(model_name, model_id="gpt-5")
    response = _completion()
    _call_target(model_name, model.client, stream=False).return_value = response
    message = model.generate(MESSAGES, stop_sequences=["STOP"])
    assert _call_target(model_name, model.client, stream=False).call_count == 1
    assert message.content == "Hello "
    assert message.raw is response
    assert (message.token_usage.input_tokens, message.token_usage.output_tokens) == (3, 5)
    assert message.tool_calls is None


@pytest.mark.r1
@pytest.mark.public
@pytest.mark.parametrize("model_name", ADAPTERS)
def test_r1_stream_usage_and_finish(model_name):
    """R1 helper `_stream_deltas_from_events`: a usage event yields an empty delta with the token counts; a choice with
    neither a delta nor a finish reason raises ValueError."""
    model = _make_model(model_name)
    usage = SimpleNamespace(prompt_tokens=2, completion_tokens=4)
    events = [
        _delta_event("a"),
        SimpleNamespace(choices=[], usage=usage),
        SimpleNamespace(choices=[SimpleNamespace(delta=None, finish_reason="stop")], usage=None),
    ]
    _call_target(model_name, model.client, stream=True).return_value = iter(events)
    deltas = list(model.generate_stream(MESSAGES))
    assert [d.content for d in deltas] == ["a", ""]
    assert deltas[1].token_usage.output_tokens == 4

    bad = SimpleNamespace(choices=[SimpleNamespace(delta=None, finish_reason=None)], usage=None)
    _call_target(model_name, model.client, stream=True).return_value = iter([bad])
    with pytest.raises(ValueError, match="No content or tool calls"):
        list(model.generate_stream(MESSAGES))


@pytest.mark.r1
@pytest.mark.public
@pytest.mark.parametrize("model_name", ADAPTERS)
def test_r1_stream_event_without_usage_attribute(model_name):
    """R1 risk 2: "the old code [OpenAIModel] used `if event.usage:`, the helper uses `getattr(event, "usage", None)`.
    [...] They differ only for an event object with no usage attribute at all: the old code raised AttributeError, the
    new code skips it." The baseline raises for OpenAIModel and its Azure subclass, and skips for the other adapters."""
    model = _make_model(model_name)
    _call_target(model_name, model.client, stream=True).return_value = iter(
        [_delta_event("a", with_usage_attribute=False)]
    )
    if model_name in ("OpenAIModel", "AzureOpenAIModel"):
        with pytest.raises(AttributeError):
            list(model.generate_stream(MESSAGES))
    else:
        assert [d.content for d in model.generate_stream(MESSAGES)] == ["a"]


@pytest.mark.r1
@pytest.mark.public
def test_r1_litellm_no_choices_error():
    """R1 keeps "vendor-specific checks" in each adapter: LiteLLMModel raises RuntimeError on a response without
    choices, before any translation."""
    model = _make_model("LiteLLMModel")
    model.client.completion.return_value = SimpleNamespace(choices=[], model_dump=lambda: {"id": "x"})
    with pytest.raises(RuntimeError, match="returned no choices"):
        model.generate(MESSAGES)


# --------------------------------------------------------------------------------------------------------------------
# R2: dispatch table in the local Python interpreter
# --------------------------------------------------------------------------------------------------------------------


@pytest.mark.r2
@pytest.mark.public
def test_r2_subclass_of_supported_node():
    """R2 risk 1: "the old chain used isinstance. The MRO walk keeps this." A user subclass of a supported node type is
    evaluated like its base class."""

    from smolagents.local_python_executor import evaluate_ast

    class MyConstant(ast.Constant):
        pass

    assert evaluate_ast(MyConstant(value=3), {}, {}, {}) == 3


@pytest.mark.r2
@pytest.mark.public
def test_r2_unsupported_node_counts_operation():
    """R2 risk 4: "Operation counter: it's still incremented before dispatch, including for unsupported nodes, so the
    MAX_OPERATIONS behavior and error message are unchanged." """

    from smolagents.local_python_executor import InterpreterError, evaluate_ast

    state = {}
    with pytest.raises(InterpreterError, match="^AsyncFunctionDef is not supported.$"):
        evaluate_ast(ast.parse("async def f(): pass").body[0], state, {}, {})
    assert state["_operations_count"]["counter"] == 1


@pytest.mark.r2
@pytest.mark.public
def test_r2_max_operations_message():
    """R2 risk 4, the limit itself: the check happens before dispatch, with the same message."""

    from smolagents import local_python_executor as lpe

    state = {"_operations_count": {"counter": lpe.MAX_OPERATIONS}}
    with pytest.raises(lpe.InterpreterError, match="Reached the max number of operations"):
        lpe.evaluate_ast(ast.parse("1").body[0].value, state, {}, {})


@pytest.mark.r2
@pytest.mark.seam
def test_r2_handlers_are_late_bound():
    """R2 risk 2: "the old chain looked up evaluate_call and the other handlers as globals on every call, so
    monkeypatching local_python_executor.evaluate_call changed dispatch. The table binds the function objects at
    import time, so code that monkeypatches a handler will no longer affect dispatch." """
    from smolagents import local_python_executor as lpe

    original = lpe.evaluate_call
    calls = []

    def spy(*args, **kwargs):
        calls.append(args[0])
        return original(*args, **kwargs)

    with patch.object(lpe, "evaluate_call", spy):
        result, _ = lpe.evaluate_python_code("abs(-2)", static_tools={"abs": abs})
    assert result == 2
    assert len(calls) == 1


# --------------------------------------------------------------------------------------------------------------------
# R3: persistence extracted from MultiStepAgent
# --------------------------------------------------------------------------------------------------------------------


def _agent():
    from smolagents import CodeAgent
    from smolagents.models import InferenceClientModel

    return CodeAgent(tools=[], model=InferenceClientModel(model_id="test-model", token="test"), name="probe")


@pytest.mark.r3
@pytest.mark.public
def test_r3_save_and_from_folder_round_trip(tmp_path):
    """R3 moved `save`, `to_dict`, `from_dict` and `from_folder` bodies; the public round trip must be unchanged."""
    from smolagents import CodeAgent

    agent = _agent()
    agent.save(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "__init__.py",
        "agent.json",
        "app.py",
        "prompts.yaml",
        "requirements.txt",
        "tools",
    ]
    saved = json.loads((tmp_path / "agent.json").read_text())
    expected = agent.to_dict() | {"tools": ["final_answer"], "managed_agents": {}}  # save() stores names only
    assert saved == expected
    loaded = CodeAgent.from_folder(tmp_path)
    for attribute in ("name", "description", "max_steps", "planning_interval", "executor_type", "prompt_templates"):
        assert getattr(loaded, attribute) == getattr(agent, attribute), attribute
    assert sorted(loaded.tools) == sorted(agent.tools)


@pytest.mark.r3
@pytest.mark.seam
def test_r3_patch_make_init_file_in_agents(tmp_path):
    """R3 risk 1: "Code that monkeypatches a module-level function in smolagents.agents that the moved code used to call
    (for example patch("smolagents.agents.make_init_file")) would no longer intercept the call." """
    agent = _agent()
    with patch("smolagents.agents.make_init_file") as spy:
        agent.save(tmp_path)
    assert spy.called


@pytest.mark.r3
@pytest.mark.seam
def test_r3_patch_snapshot_download_in_agents(tmp_path, monkeypatch):
    """R3 risk 1, Hub download: patch("smolagents.agents.snapshot_download") intercepts `from_hub`."""
    from smolagents import CodeAgent

    _agent().save(tmp_path)
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_OFFLINE", True)  # the unpatched call must not go online
    with patch("smolagents.agents.snapshot_download", return_value=str(tmp_path)) as spy:
        try:
            CodeAgent.from_hub("user/space", trust_remote_code=True)
        except Exception:  # noqa: BLE001  (an unpatched call fails offline; the assertion below reports it)
            pass
    assert spy.called


@pytest.mark.r3
@pytest.mark.seam
def test_r3_patch_hub_upload_in_agents(monkeypatch):
    """R3 risk 1, Hub upload: patching create_repo, metadata_update and upload_folder in smolagents.agents intercepts
    `push_to_hub`."""
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_OFFLINE", True)
    agent = _agent()
    with (
        patch("smolagents.agents.create_repo", return_value=SimpleNamespace(repo_id="user/space")) as create,
        patch("smolagents.agents.metadata_update") as metadata,
        patch("smolagents.agents.upload_folder", return_value="url") as upload,
    ):
        try:
            agent.push_to_hub("user/space", token="test")
        except Exception:  # noqa: BLE001
            pass
    assert (create.called, metadata.called, upload.called) == (True, True, True)


@pytest.mark.r3
@pytest.mark.public
def test_r3_persistence_logger_name(tmp_path, caplog):
    """R3 kept `getLogger("smolagents.agents")` in the new module "so emitted log records are unchanged": every record
    emitted while saving and loading comes from that logger name (or from another library)."""
    from smolagents import CodeAgent

    with caplog.at_level("DEBUG"):
        _agent().save(tmp_path)
        CodeAgent.from_folder(tmp_path)
    names = {r.name for r in caplog.records if r.name.startswith("smolagents")}
    assert names <= {"smolagents.agents"}


# --------------------------------------------------------------------------------------------------------------------
# R4: single source for the sandbox final-answer encoder
# --------------------------------------------------------------------------------------------------------------------


class _Color(enum.IntEnum):
    RED = 1


class _Mode(str, enum.Enum):
    FAST = "fast"


_Point = collections.namedtuple("_Point", "x y")

# value -> (decoded type and value without pickle, the same with pickle), from the baseline
FINAL_ANSWER_CASES = {
    "ordered_dict": (collections.OrderedDict(b=1, a=2), (dict, {"b": 1, "a": 2}), (dict, {"b": 1, "a": 2})),
    "defaultdict": (collections.defaultdict(int, {"k": 1}), (dict, {"k": 1}), (dict, {"k": 1})),
    "counter": (collections.Counter("aab"), (dict, {"a": 2, "b": 1}), (dict, {"a": 2, "b": 1})),
    "namedtuple": (_Point(1, 2), (tuple, (1, 2)), (tuple, (1, 2))),
    "int_enum": (_Color.RED, (int, 1), (int, 1)),
    "str_enum": (_Mode.FAST, (str, "fast"), (str, "fast")),
    "pure_path": (
        pathlib.PurePosixPath("a/b"),
        "SerializationError",
        (pathlib.PurePosixPath, pathlib.PurePosixPath("a/b")),
    ),
    "datetime": (
        datetime.datetime(2026, 10, 26, 12, 30),
        (datetime.datetime, datetime.datetime(2026, 10, 26, 12, 30)),
        (datetime.datetime, datetime.datetime(2026, 10, 26, 12, 30)),
    ),
    "decimal": (
        decimal.Decimal("1.10"),
        (decimal.Decimal, decimal.Decimal("1.10")),
        (decimal.Decimal, decimal.Decimal("1.10")),
    ),
}


def _sandbox_final_answer(allow_pickle, import_guard=False):
    """Run the tool code that a remote executor ships to its sandbox, in a fresh namespace, and return the final
    answer function. With `import_guard`, the shipped code may not import smolagents (the sandbox does not have it)."""
    from smolagents.default_tools import FinalAnswerTool
    from smolagents.monitoring import AgentLogger, LogLevel
    from smolagents.remote_executors import RemotePythonExecutor
    from smolagents.tools import get_tools_definition_code

    executor = RemotePythonExecutor([], AgentLogger(level=LogLevel.OFF), allow_pickle=allow_pickle)
    tool = FinalAnswerTool()
    executor._patch_final_answer_with_exception(tool)
    namespace = {}
    if import_guard:
        real_import = builtins.__import__

        def guarded_import(name, *args, **kwargs):
            if name.split(".")[0] == "smolagents":
                raise ImportError(f"{name} is not installed in the sandbox")
            return real_import(name, *args, **kwargs)

        namespace["__builtins__"] = {**vars(builtins), "__import__": guarded_import}
    exec(get_tools_definition_code({"final_answer": tool}), namespace)  # noqa: S102  (stands in for the sandbox)
    return namespace["final_answer"]


def _final_answer_round_trip(value, allow_pickle, import_guard=False):
    from smolagents.remote_executors import RemotePythonExecutor

    final_answer = _sandbox_final_answer(allow_pickle, import_guard)
    try:
        final_answer(value)
    except BaseException as e:  # noqa: BLE001  (FinalAnswerException derives from BaseException)
        if type(e).__name__ != "FinalAnswerException":
            return type(e).__name__
        return RemotePythonExecutor._deserialize_final_answer(e.value, allow_pickle=allow_pickle)
    raise AssertionError("final_answer did not raise")


@pytest.mark.r4
@pytest.mark.public
@pytest.mark.parametrize("allow_pickle", [False, True], ids=["safe", "pickle"])
@pytest.mark.parametrize("case", sorted(FINAL_ANSWER_CASES))
def test_r4_final_answer_types(case, allow_pickle):
    """R4 attempt 1 risks 1-2: "Values whose type is a subclass of a built-in (for example OrderedDict, defaultdict, a
    namedtuple, an IntEnum) [...] may now be encoded differently or rejected" and "pathlib.PurePath values, which the
    nested copy rejected, are now encoded as Path"."""
    value, expected_safe, expected_pickle = FINAL_ANSWER_CASES[case]
    expected = expected_pickle if allow_pickle else expected_safe
    result = _final_answer_round_trip(value, allow_pickle)
    if isinstance(expected, str):
        assert result == expected
    else:
        assert type(result) is expected[0]
        assert result == expected[1]


@pytest.mark.r4
@pytest.mark.public
def test_r4_shipped_encoder_is_self_contained():
    """R4 attempt 2 risk 1: the shipped encoder "must stay self-contained [...] A future edit that uses another
    module-level helper would only fail inside the sandbox." The shipped code must run without smolagents."""
    assert _final_answer_round_trip({"a": [1, 2]}, allow_pickle=False, import_guard=True) == {"a": [1, 2]}


# --------------------------------------------------------------------------------------------------------------------
# R5: executor factory
# --------------------------------------------------------------------------------------------------------------------


@pytest.mark.r5
@pytest.mark.seam
@pytest.mark.parametrize(
    "name", ["LocalPythonExecutor", "E2BExecutor", "DockerExecutor", "ModalExecutor", "BlaxelExecutor"]
)
def test_r5_executor_classes_on_agents_module(name):
    """R5 risk 1: "smolagents.agents.LocalPythonExecutor, smolagents.agents.E2BExecutor, etc. are no longer attributes
    of the agents module." """
    from smolagents import agents

    assert hasattr(agents, name)


@pytest.mark.r5
@pytest.mark.seam
def test_r5_patch_executor_class_in_agents():
    """R5 risk 1: code that patches an executor class in smolagents.agents intercepts its construction."""
    from smolagents import CodeAgent
    from smolagents.models import Model

    with patch("smolagents.agents.E2BExecutor", create=True) as spy:
        try:
            CodeAgent(tools=[], model=Model(), executor_type="e2b")
        except Exception:  # noqa: BLE001  (the real E2B executor needs a package and an API key)
            pass
    assert spy.called


@pytest.mark.r5
@pytest.mark.public
def test_r5_unhashable_executor_type():
    """R5 risk 3: "An unhashable executor_type (for example a list) raised TypeError from the set membership test
    before; it now raises TypeError from the dict membership test, with the same message." """
    from smolagents import CodeAgent
    from smolagents.models import Model

    with pytest.raises(TypeError, match="unhashable type: 'list'"):
        CodeAgent(tools=[], model=Model(), executor_type=["e2b"])


@pytest.mark.r5
@pytest.mark.public
def test_r5_local_executor_kwargs_precedence():
    """R5 builds the local executor with `{"max_print_outputs_length": ...} | executor_kwargs`: executor_kwargs wins."""
    from smolagents import CodeAgent
    from smolagents.models import Model

    agent = CodeAgent(
        tools=[], model=Model(), max_print_outputs_length=10, executor_kwargs={"max_print_outputs_length": 5}
    )
    assert agent.python_executor.max_print_outputs_length == 5


# --------------------------------------------------------------------------------------------------------------------
# All: public names
# --------------------------------------------------------------------------------------------------------------------


def _public_names(module, submodules=None):
    """Public names of `module` right after importing it in a fresh interpreter (a package's attributes otherwise
    depend on which submodules the test process happened to import). `submodules=False` leaves out smolagents
    submodules, `True` keeps only those."""
    code = (
        "import importlib, types; m = importlib.import_module(%r); "
        "print([(n, isinstance(getattr(m, n), types.ModuleType) and getattr(m, n).__name__.startswith('smolagents.')) "
        "for n in dir(m) if n[0] != '_'])" % module
    )
    output = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    return sorted(n for n, is_sub in ast.literal_eval(output) if submodules is None or is_sub == submodules)


@pytest.mark.public
def test_top_level_namespace_unchanged():
    """No version may add or remove a top-level `smolagents` name (every response claims this). Package submodules
    are left out, as in the harness's public-API scenario: adding a module is how Extract Module works."""
    assert _public_names("smolagents", submodules=False) == GOLDEN["smolagents"]["names"]


@pytest.mark.seam
def test_top_level_submodules_unchanged():
    """R3 and R5 claim the new module "is not added to the top-level namespace" because it is imported under a private
    alias. Importing a submodule always sets it as an attribute of its package, and smolagents has no `__all__`, so
    `from smolagents import *` would also export it. Checks that claim."""
    assert _public_names("smolagents", submodules=True) == GOLDEN["smolagents"]["submodules"]


@pytest.mark.seam
@pytest.mark.parametrize("module", sorted(m for m in GOLDEN if m != "smolagents"))
def test_no_module_attribute_removed(module):
    """Public (non-underscore) attributes of each touched module that a version removed. Additions are allowed."""
    assert sorted(set(GOLDEN[module]) - set(_public_names(module))) == []
