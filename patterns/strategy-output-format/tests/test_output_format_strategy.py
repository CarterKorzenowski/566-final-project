# =============================================================================================
# CIS-566 Refactoring: tests for the Strategy pattern applied to CodeAgent's output format
# =============================================================================================
"""
Unit tests for the Strategy refactoring of CodeAgent's output format (CIS 566).

Group 1: EQUIVALENCE tests run on BOTH the original and the refactored code.
         Expected values were recorded by running the original smolagents v1.26.0
         (see checks/probe_step.py and results/probe-original.json).
Group 2: PATTERN tests check the strategies themselves. They are skipped on the original code.

Run from the strategy-output-format folder:
    original:    python -m pytest tests -q
    refactored:  PowerShell: $env:PYTHONPATH="src"; python -m pytest tests -q
                 (bash: PYTHONPATH=src python -m pytest tests -q)
"""

import importlib.resources
import json
from unittest.mock import MagicMock

import pytest
import yaml

from smolagents import agents
from smolagents.agents import CodeAgent
from smolagents.memory import ActionStep
from smolagents.models import ChatMessage, ChatMessageStreamDelta, MessageRole
from smolagents.monitoring import LogLevel, Timing
from smolagents.utils import AgentParsingError


def make_agent(reply, structured=False, streaming=False, **kwargs):
    """A CodeAgent whose (fake) model always answers `reply`."""
    model = MagicMock()
    model.generate.return_value = ChatMessage(role=MessageRole.ASSISTANT, content=reply)
    model.generate_stream.return_value = iter([ChatMessageStreamDelta(content=reply)])
    agent = CodeAgent(
        tools=[],
        model=model,
        use_structured_outputs_internally=structured,
        stream_outputs=streaming,
        verbosity_level=LogLevel.OFF,
        **kwargs,
    )
    agent.python_executor.send_tools({})
    return agent, model


def run_step(agent):
    """Run one action step. Returns (list of event type names, the memory step)."""
    step = ActionStep(step_number=1, timing=Timing(start_time=0.0))
    events = [type(event).__name__ for event in agent._step_stream(step)]
    return events, step


def load_templates(filename):
    return yaml.safe_load(importlib.resources.files("smolagents.prompts").joinpath(filename).read_text())


CODE_REPLY = "Thought: add\n<code>\nx = 6 * 7\nx\n"
JSON_REPLY = json.dumps({"thought": "add", "code": "x = 6 * 7\nx"})


# --------------------------------------------------------------------------- Group 1: equivalence
@pytest.mark.parametrize(
    "structured, template_file",
    [(False, "code_agent.yaml"), (True, "structured_code_agent.yaml")],
)
def test_each_mode_loads_its_own_prompt_templates(structured, template_file):
    agent, _ = make_agent("", structured=structured)
    reference, _ = make_agent("", prompt_templates=load_templates(template_file))
    assert agent.system_prompt == reference.system_prompt


def test_explicit_prompt_templates_still_win_in_structured_mode():
    templates = load_templates("code_agent.yaml")
    agent, _ = make_agent("", structured=True, prompt_templates=templates)
    reference, _ = make_agent("", prompt_templates=templates)
    assert agent.system_prompt == reference.system_prompt


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("structured", [False, True])
def test_model_receives_the_same_arguments(structured, streaming):
    agent, model = make_agent(JSON_REPLY if structured else CODE_REPLY, structured, streaming)
    run_step(agent)
    call = model.generate_stream.call_args if streaming else model.generate.call_args
    assert call.kwargs["stop_sequences"] == ["Observation:", "Calling tools:", "</code>"]
    if structured:
        assert call.kwargs["response_format"] is agents.CODEAGENT_RESPONSE_FORMAT
    else:
        assert "response_format" not in call.kwargs


# (name, structured, model reply, expected stored text, expected extracted code)
STEP_CASES = [
    ("codeblock_missing_closing_tag_is_added", False, CODE_REPLY, CODE_REPLY + "</code>", "x = 6 * 7\nx"),
    ("codeblock_closing_tag_not_doubled", False, CODE_REPLY + "</code>", CODE_REPLY + "</code>", "x = 6 * 7\nx"),
    # Pre-existing quirk, preserved: an empty reply is not an error, it "runs" empty code.
    ("codeblock_empty_reply", False, "", "", ""),
    ("structured_stored_unchanged", True, JSON_REPLY, JSON_REPLY, "x = 6 * 7\nx"),
    (
        "structured_tags_inside_code_are_stripped",
        True,
        json.dumps({"thought": "add", "code": "<code>\ny = 5\ny\n</code>"}),
        json.dumps({"thought": "add", "code": "<code>\ny = 5\ny\n</code>"}),
        "y = 5\ny",
    ),
]


@pytest.mark.parametrize("name, structured, reply, stored, code", STEP_CASES, ids=[c[0] for c in STEP_CASES])
def test_step_stores_and_extracts_the_same_as_original(name, structured, reply, stored, code):
    agent, _ = make_agent(reply, structured)
    events, step = run_step(agent)
    assert step.model_output == stored
    assert step.model_output_message.content == stored
    assert step.code_action == code
    assert events == ["ToolCall", "ActionOutput"]


@pytest.mark.parametrize("structured", [False, True])
def test_streaming_yields_the_same_events(structured):
    agent, _ = make_agent(JSON_REPLY if structured else CODE_REPLY, structured, streaming=True)
    events, step = run_step(agent)
    assert events == ["ChatMessageStreamDelta", "ToolCall", "ActionOutput"]
    assert step.code_action == "x = 6 * 7\nx"


# (name, structured, model reply, start of the expected error message)
ERROR_CASES = [
    (
        "codeblock_no_code_block",
        False,
        "I will not write code.",
        "Error in code parsing:\nYour code snippet is invalid, because the regex pattern",
    ),
    ("structured_invalid_json", True, "not json at all", "Error in code parsing:\nExpecting value: line 1 column 1"),
    ("structured_missing_code_key", True, json.dumps({"thought": "oops"}), "Error in code parsing:\n'code'"),
]


@pytest.mark.parametrize("name, structured, reply, message_start", ERROR_CASES, ids=[c[0] for c in ERROR_CASES])
def test_parsing_errors_are_the_same_as_original(name, structured, reply, message_start):
    agent, _ = make_agent(reply, structured)
    with pytest.raises(AgentParsingError) as error:
        run_step(agent)
    assert str(error.value).startswith(message_start)


def test_backward_compatible_flag_is_still_set():
    agent, _ = make_agent("", structured=True)
    assert agent._use_structured_outputs_internally is True


# --------------------------------------------------------------------------- Group 2: the pattern
refactored_only = pytest.mark.skipif(not hasattr(agents, "CodeOutputFormat"), reason="original code has no strategies")


@refactored_only
@pytest.mark.parametrize(
    "structured, strategy_name", [(False, "CodeBlockOutputFormat"), (True, "StructuredJsonOutputFormat")]
)
def test_flag_selects_the_matching_strategy(structured, strategy_name):
    agent, _ = make_agent("", structured=structured)
    assert type(agent.output_format).__name__ == strategy_name


@refactored_only
def test_strategy_interface_cannot_be_used_directly():
    with pytest.raises(TypeError):
        agents.CodeOutputFormat()


@refactored_only
def test_concrete_strategies_in_isolation():
    tags = ("<code>", "</code>")
    code_block, structured = agents.CodeBlockOutputFormat(), agents.StructuredJsonOutputFormat()
    assert code_block.generation_kwargs() == {}
    assert structured.generation_kwargs() == {"response_format": agents.CODEAGENT_RESPONSE_FORMAT}
    assert code_block.finalize_output_text("<code>x</code>", tags) == "<code>x</code>"
    assert code_block.finalize_output_text("<code>x", tags) == "<code>x</code>"
    assert structured.finalize_output_text("<code>x", tags) == "<code>x"
    assert code_block.extract_code("<code>a = 1</code>", tags) == "a = 1"
    assert structured.extract_code('{"code": "a = 1"}', tags) == "a = 1"


@refactored_only
def test_new_format_plugs_in_without_editing_code_agent():
    # Open/Closed: a third format is just one more class. CodeAgent itself is not touched.
    class WholeReplyIsCodeFormat(agents.CodeOutputFormat):
        prompt_templates_file = "code_agent.yaml"

        def generation_kwargs(self):
            return {"temperature": 0}

        def finalize_output_text(self, output_text, code_block_tags):
            return output_text

        def extract_code(self, output_text, code_block_tags):
            return output_text.strip()

    agent, model = make_agent("y = 40 + 2\ny")
    agent.output_format = WholeReplyIsCodeFormat()  # the client swaps the strategy
    events, step = run_step(agent)
    assert model.generate.call_args.kwargs["temperature"] == 0
    assert step.code_action == "y = 40 + 2\ny"
    assert step.action_output == 42
