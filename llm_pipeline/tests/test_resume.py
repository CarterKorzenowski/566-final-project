import json

import pytest

from llm_pipeline.llm_pattern_analysis import build_batches, load_resume_findings
from llm_pipeline.source_inventory import inventory_as_dict, inventory_source


def _pattern(file: str, symbol: str, priority: int = 1) -> dict:
    return {
        "pattern": "Strategy",
        "priority": priority,
        "applicable": True,
        "reason": "Evidence from the analyzed source.",
        "locations": [
            {
                "file": file,
                "symbols": [symbol],
                "evidence": "A source-backed observation.",
            }
        ],
        "expected_benefit": "Improved separation of responsibilities.",
        "risks": "Behavior could change.",
        "behavior_test": "Run the existing behavior tests.",
    }


def test_batches_do_not_mix_source_files(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "a.py").write_text("class Alpha:\n    pass\n", encoding="utf-8")
    (source_dir / "b.py").write_text("class Beta:\n    pass\n", encoding="utf-8")
    modules = inventory_source(source_dir)

    batches = build_batches(source_dir, modules, 1024)

    assert len(batches) == 2
    assert [{segment.path for segment in batch} for batch in batches] == [
        {"a.py"},
        {"b.py"},
    ]


def test_resume_reuses_and_revalidates_earlier_responses(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "a.py").write_text("class Alpha:\n    pass\n", encoding="utf-8")
    (source_dir / "b.py").write_text("class Beta:\n    pass\n", encoding="utf-8")
    modules = inventory_source(source_dir)
    inventory = inventory_as_dict(source_dir)
    known_symbols = {
        module.path: set(
            module.classes
            + module.functions
            + module.qualified_methods
            + module.module_variables
        )
        for module in modules
    }
    previous_run = tmp_path / "previous"
    prompts = previous_run / "prompts"
    responses = previous_run / "responses"
    prompts.mkdir(parents=True)
    responses.mkdir()
    (previous_run / "source_inventory.json").write_text(
        json.dumps(inventory),
        encoding="utf-8",
    )
    (prompts / "batch-001.txt").write_text(
        "--- SOURCE FILE: a.py (part 1/1, lines 1-2) ---\n"
        "class Alpha:\n    pass\n"
        "--- END SOURCE FILE: a.py ---",
        encoding="utf-8",
    )
    (responses / "batch-001.txt").write_text(
        json.dumps({"patterns": [_pattern("a.py", "Alpha")]}),
        encoding="utf-8",
    )

    findings, batches = load_resume_findings(
        previous_run,
        "b.py",
        inventory,
        modules,
        known_symbols,
    )

    assert batches == ["batch-001"]
    assert findings == [{"patterns": [_pattern("a.py", "Alpha")]}]


def test_resume_fails_when_an_earlier_response_is_missing(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "a.py").write_text("class Alpha:\n    pass\n", encoding="utf-8")
    (source_dir / "b.py").write_text("class Beta:\n    pass\n", encoding="utf-8")
    modules = inventory_source(source_dir)
    inventory = inventory_as_dict(source_dir)
    known_symbols = {
        module.path: set(
            module.classes
            + module.functions
            + module.qualified_methods
            + module.module_variables
        )
        for module in modules
    }
    previous_run = tmp_path / "previous"
    prompts = previous_run / "prompts"
    responses = previous_run / "responses"
    prompts.mkdir(parents=True)
    responses.mkdir()
    (previous_run / "source_inventory.json").write_text(
        json.dumps(inventory),
        encoding="utf-8",
    )
    (prompts / "batch-001.txt").write_text(
        "--- SOURCE FILE: a.py (part 1/1, lines 1-2) ---\n"
        "class Alpha:\n    pass\n"
        "--- END SOURCE FILE: a.py ---",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="no response for earlier batch"):
        load_resume_findings(
            previous_run,
            "b.py",
            inventory,
            modules,
            known_symbols,
        )
