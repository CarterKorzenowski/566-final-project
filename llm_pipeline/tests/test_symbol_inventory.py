import pytest

from llm_pipeline.llm_pattern_analysis import validate_analysis
from llm_pipeline.source_inventory import inventory_source


def _analysis(symbol: str) -> dict:
    return {
        "patterns": [
            {
                "pattern": "Strategy",
                "priority": 1,
                "applicable": True,
                "reason": "A reason based on source evidence.",
                "locations": [
                    {
                        "file": "default_tools.py",
                        "symbols": [symbol],
                        "evidence": "A source-backed observation.",
                    }
                ],
                "expected_benefit": "A maintainability benefit.",
                "risks": "A behavior-preservation risk.",
                "behavior_test": "A relevant behavior test.",
            }
        ]
    }


def test_validator_accepts_qualified_class_methods(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "default_tools.py").write_text(
        "class WebSearchTool:\n"
        "    def search(self, query):\n"
        "        return query\n",
        encoding="utf-8",
    )
    module, = inventory_source(source_dir)
    symbols = (
        set(module.classes)
        | set(module.functions)
        | set(module.qualified_methods)
        | set(module.module_variables)
    )

    assert "WebSearchTool.search" in module.qualified_methods
    validate_analysis(
        _analysis("WebSearchTool.search"),
        {"default_tools.py": symbols},
        {"default_tools.py"},
    )


def test_validator_rejects_unknown_qualified_method(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "default_tools.py").write_text(
        "class WebSearchTool:\n"
        "    def search(self, query):\n"
        "        return query\n",
        encoding="utf-8",
    )
    module, = inventory_source(source_dir)
    symbols = (
        set(module.classes)
        | set(module.functions)
        | set(module.qualified_methods)
        | set(module.module_variables)
    )

    with pytest.raises(ValueError, match="WebSearchTool.not_a_method"):
        validate_analysis(
            _analysis("WebSearchTool.not_a_method"),
            {"default_tools.py": symbols},
            {"default_tools.py"},
        )
