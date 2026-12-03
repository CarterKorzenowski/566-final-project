import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from llm_pipeline.llm_pattern_analysis import call_llm


def test_gemini_request_uses_strict_schema_response_format(monkeypatch):
    schema = json.loads(
        Path("llm_pipeline/output_schemas/pattern_analysis.json").read_text(
            encoding="utf-8"
        )
    )
    completion = Mock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content='{"patterns": []}')
                )
            ]
        )
    )
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=completion))

    content = call_llm(
        "Analyze source",
        {"model": "gemini/gemini-2.5-flash", "api_key": "test-key"},
        schema,
        "gemini",
    )

    response_format = completion.call_args.kwargs["response_format"]
    assert content == '{"patterns": []}'
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["name"] == "pattern_analysis"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["schema"] == {
        key: value for key, value in schema.items() if key != "$schema"
    }


def test_codex_request_keeps_json_object_mode(monkeypatch):
    completion = Mock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content='{"patterns": []}')
                )
            ]
        )
    )
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(completion=completion))

    call_llm(
        "Analyze source",
        {"model": "openai/gpt-5-codex"},
        {"type": "object"},
        "codex",
    )

    assert completion.call_args.kwargs["response_format"] == {
        "type": "json_object"
    }
