import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

try:
    from .source_inventory import ModuleInventory, inventory_as_dict, inventory_source
except ImportError:
    from source_inventory import ModuleInventory, inventory_as_dict, inventory_source


WORKSPACE = Path(__file__).resolve().parents[1]
PROVIDER_DEFAULTS = {
    "qwen": {
        "model": "ollama_chat/qwen2.5-coder:3b",
        "api_base": "http://localhost:11434",
    },
    "codex": {
        "model": "openai/gpt-5-codex",
        "api_base": None,
        "api_key_env": "OPENAI_API_KEY",
    },
    "gemini": {
        "model": "gemini/gemini-3.1-flash-lite",
        # "model": "gemini/gemini-3.5-flash-lite",
        # "model": "gemini/gemini-3.8-flash",
        # "model": "gemini/gemini-4-hydrogen",
        "api_base": None,
        "api_key_env": "GEMINI_API_KEY",
    },
}
OUTPUT_SCHEMA_PATH = WORKSPACE / "llm_pipeline" / "output_schemas" / "pattern_analysis.json"
PROMPT_PATH = WORKSPACE / "llm_pipeline" / "prompt_templates" / "pattern_analysis.txt"


@dataclass(frozen=True)
class SourceSegment:
    path: str
    part: int
    parts: int
    start_line: int
    end_line: int
    content: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze Python source for design patterns using a direct LLM call."
    )
    parser.add_argument(
        "--provider",
        choices=tuple(PROVIDER_DEFAULTS),
        default="qwen",
        help="LLM provider; this calls LiteLLM directly and does not run a SmolAgents agent.",
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=WORKSPACE / "smolagents" / "src" / "smolagents",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override the provider's default LiteLLM model ID.",
    )
    parser.add_argument(
        "--api-base",
        default=None,
        help="Override the provider's API base URL.",
    )
    parser.add_argument(
        "--api-key-env",
        default=None,
        help="Override the provider's default API-key environment variable.",
    )
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=WORKSPACE / "llm_pipeline" / "runs",
    )
    parser.add_argument(
        "--max-batch-chars",
        type=int,
        default=30000,
        help="Maximum source characters sent in each analysis request.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Save all prompts and source batches without calling the LLM.",
    )
    return parser.parse_args()


def split_file(path: str, source: str, max_chars: int) -> list[SourceSegment]:
    lines = source.splitlines(keepends=True)
    if not lines:
        lines = [""]

    raw_segments: list[tuple[int, int, str]] = []
    current_lines: list[str] = []
    current_size = 0
    start_line = 1

    for line_number, line in enumerate(lines, start=1):
        if len(line) > max_chars:
            if current_lines:
                raw_segments.append(
                    (start_line, line_number - 1, "".join(current_lines))
                )
                current_lines = []
                current_size = 0
            for offset in range(0, len(line), max_chars):
                raw_segments.append(
                    (line_number, line_number, line[offset : offset + max_chars])
                )
            start_line = line_number + 1
            continue

        if current_lines and current_size + len(line) > max_chars:
            raw_segments.append(
                (start_line, line_number - 1, "".join(current_lines))
            )
            current_lines = []
            current_size = 0
            start_line = line_number
        current_lines.append(line)
        current_size += len(line)

    if current_lines:
        raw_segments.append(
            (start_line, len(lines), "".join(current_lines))
        )

    total_parts = len(raw_segments)
    return [
        SourceSegment(
            path=path,
            part=part,
            parts=total_parts,
            start_line=start,
            end_line=end,
            content=content,
        )
        for part, (start, end, content) in enumerate(raw_segments, start=1)
    ]


def build_batches(
    source_dir: Path,
    modules: list[ModuleInventory],
    max_chars: int,
) -> list[list[SourceSegment]]:
    batches: list[list[SourceSegment]] = []
    current_batch: list[SourceSegment] = []
    current_size = 0

    for module in modules:
        source = (source_dir / module.path).read_text(encoding="utf-8")
        for segment in split_file(module.path, source, max_chars):
            segment_size = len(segment.content)
            if current_batch and current_size + segment_size > max_chars:
                batches.append(current_batch)
                current_batch = []
                current_size = 0
            current_batch.append(segment)
            current_size += segment_size

    if current_batch:
        batches.append(current_batch)
    return batches


def parse_json_response(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    print("content3: ", content)
    result = json.loads(content)
    if not isinstance(result, dict):
        raise ValueError("LLM response must be a JSON object.")
    return result


def validate_analysis(
    analysis: dict,
    known_symbols: dict[str, set[str]],
    allowed_paths: set[str] | None = None,
) -> None:
    patterns = analysis.get("patterns")
    if not isinstance(patterns, list):
        raise ValueError("LLM analysis must contain a 'patterns' array.")

    priorities: list[int] = []
    required_fields = {
        "pattern",
        "priority",
        "applicable",
        "reason",
        "locations",
        "expected_benefit",
        "risks",
        "behavior_test",
    }

    for item in patterns:
        if not isinstance(item, dict):
            raise ValueError("Each pattern entry must be an object.")
        missing = required_fields - item.keys()
        if missing:
            raise ValueError(f"Pattern entry is missing fields: {sorted(missing)}")
        if not isinstance(item["priority"], int) or isinstance(item["priority"], bool):
            raise ValueError("Pattern priority must be an integer.")
        if item["priority"] < 1:
            raise ValueError("Pattern priority must be positive.")
        if not isinstance(item["pattern"], str) or not item["pattern"].strip():
            raise ValueError("Pattern name must be a non-empty string.")
        if not isinstance(item["applicable"], bool):
            raise ValueError("Pattern applicability must be a boolean.")
        for field in ("reason", "expected_benefit", "risks", "behavior_test"):
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(f"Pattern field '{field}' must be a non-empty string.")
        if not isinstance(item["locations"], list) or not 1 <= len(item["locations"]) <= 2:
            raise ValueError("Each pattern must have one or two locations.")
        priorities.append(item["priority"])

        for location in item["locations"]:
            if not isinstance(location, dict) or not {
                "file",
                "symbols",
                "evidence",
            }.issubset(location):
                raise ValueError("Each location must include file, symbols, and evidence.")
            path = location["file"]
            print(path)
            if not isinstance(path, str) or not path:
                raise ValueError("Location file path must be a non-empty string.")
            if path not in known_symbols or (allowed_paths is not None and path not in allowed_paths):
                raise ValueError(f"LLM referenced a source file not provided: {path}")
            if not isinstance(location["evidence"], str) or not location["evidence"].strip():
                raise ValueError(f"Location evidence must be a non-empty string for {path}.")
            symbols = location["symbols"]
            if not isinstance(symbols, list) or any(not isinstance(symbol, str) for symbol in symbols):
                raise ValueError(f"Invalid symbol list for {path}.")
            print("set(symbols): ", set(symbols))
            print("known_symbols[path]: ", known_symbols[path])
            unknown_symbols = set(symbols) - known_symbols[path]
            if unknown_symbols:
                raise ValueError(
                    f"LLM referenced unknown symbols in {path}: {sorted(unknown_symbols)}"
                )

    if len(set(priorities)) != len(priorities):
        raise ValueError("Pattern priorities must be unique.")
    if priorities != sorted(priorities):
        raise ValueError("Pattern priorities must be in ascending order.")


def model_settings(args: argparse.Namespace) -> dict:
    defaults = PROVIDER_DEFAULTS[args.provider]
    settings = {
        "model": args.model or defaults["model"],
        "api_base": args.api_base or defaults["api_base"],
    }
    if args.provider in ("codex", "gemini"):
        load_dotenv(WORKSPACE / ".env")
        key_env = args.api_key_env or defaults["api_key_env"]
        api_key = os.environ.get(key_env)
        if args.provider == "codex" and not api_key:
            for name in ("CODEX_API_KEY", "OPENAI_API_KEY"):
                api_key = os.environ.get(name)
                if api_key:
                    break
        if not api_key:
            if args.provider == "gemini":
                raise EnvironmentError(
                    f"Gemini requires an API key in the workspace .env file or "
                    f"process environment variable {key_env}."
                )
            raise EnvironmentError(
                "Codex requires an API key in the workspace .env file or process "
                "environment (OPENAI_API_KEY or CODEX_API_KEY)."
            )
        settings["api_key"] = api_key
    return settings


def call_llm(
    prompt: str,
    settings: dict,
    schema: dict,
    provider: str,
) -> str:
    if provider == "qwen":
        try:
            import requests
        except ModuleNotFoundError as error:
            raise ModuleNotFoundError(
                "The Ollama analysis stage requires requests."
            ) from error

        model_name = settings["model"].removeprefix("ollama_chat/")
        endpoint = f"{settings['api_base'].rstrip('/')}/api/chat"
        response = requests.post(
            endpoint,
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "format": schema,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=(10, 600),
        )
        response.raise_for_status()
        try:
            payload = response.json()
        except ValueError as error:
            raise RuntimeError(
                f"Ollama returned a non-JSON response from {endpoint}."
            ) from error

        message = payload.get("message") if isinstance(payload, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty chat message.")
        return content

    try:
        import litellm
    except ModuleNotFoundError as error:
        raise ModuleNotFoundError(
            "The LLM analysis stage requires LiteLLM. Install it with "
            "`pip install 'smolagents[litellm]'`."
        ) from error

    if provider == "gemini":
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "pattern_analysis",
                "schema": {
                    key: value
                    for key, value in schema.items()
                    if key != "$schema"
                },
                "strict": True,
            },
        }
    else:
        response_format = {"type": "json_object"}

    response = litellm.completion(
        model=settings["model"],
        messages=[{"role": "user", "content": prompt}],
        response_format=response_format,
        **{
            key: value
            for key, value in settings.items()
            if key != "model" and value is not None
        },
    )
    content = response.choices[0].message.content
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("LLM returned an empty response.")
    return content


def make_batch_prompt(
    prompt_template: str,
    schema: dict,
    batch: list[SourceSegment],
    inventory: dict,
) -> str:
    paths = {segment.path for segment in batch}
    module_context = [
        module for module in inventory["modules"] if module["path"] in paths
    ]
    source_text = "\n\n".join(
        (
            f"--- SOURCE FILE: {segment.path} "
            f"(part {segment.part}/{segment.parts}, lines "
            f"{segment.start_line}-{segment.end_line}) ---\n"
            f"{segment.content}\n"
            f"--- END SOURCE FILE: {segment.path} ---"
        )
        for segment in batch
    )
    return (
        f"{prompt_template}\n\n"
        "SOURCE INVENTORY FOR THE FILES INCLUDED IN THIS REQUEST:\n"
        f"{json.dumps(module_context, indent=2)}\n\n"
        "SOURCE CODE:\n"
        f"{source_text}\n\n"
        "REQUIRED JSON SCHEMA:\n"
        f"{json.dumps(schema, indent=2)}"
    )


def make_consolidation_prompt(
    schema: dict,
    findings: list[dict],
    inventory: dict,
) -> str:
    return (
        "You are consolidating architecture-analysis findings from separate "
        "Python source batches. Merge duplicate findings and rank the remaining "
        "findings by likely maintainability benefit, feasibility, and behavior "
        "preservation risk. Do not introduce any finding that is unsupported by "
        "the supplied module-level findings. Keep file paths and symbols exactly "
        "as written, and renumber priorities from 1. This is analysis only; do "
        "not produce or modify code.\n\n"
        "SOURCE INVENTORY:\n"
        f"{json.dumps(inventory, indent=2)}\n\n"
        "MODULE-LEVEL FINDINGS:\n"
        f"{json.dumps(findings, indent=2)}\n\n"
        "REQUIRED JSON SCHEMA:\n"
        f"{json.dumps(schema, indent=2)}"
    )


def main() -> None:
    args = parse_args()
    if args.max_batch_chars < 1024:
        raise ValueError("--max-batch-chars must be at least 1024.")

    source_dir = args.source.resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    modules = inventory_source(source_dir)
    if not modules:
        raise ValueError(f"No Python source files found in {source_dir}")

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
    batches = build_batches(source_dir, modules, args.max_batch_chars)
    prompt_template = PROMPT_PATH.read_text(encoding="utf-8")
    schema = json.loads(OUTPUT_SCHEMA_PATH.read_text(encoding="utf-8"))
    settings = model_settings(args) if not args.dry_run else {
        "model": args.model or PROVIDER_DEFAULTS[args.provider]["model"],
        "api_base": args.api_base or PROVIDER_DEFAULTS[args.provider]["api_base"],
    }

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = args.runs_dir.resolve() / timestamp
    prompt_dir = run_dir / "prompts"
    response_dir = run_dir / "responses"
    prompt_dir.mkdir(parents=True, exist_ok=False)
    response_dir.mkdir()
    (run_dir / "source_inventory.json").write_text(
        json.dumps(inventory, indent=2),
        encoding="utf-8",
    )

    findings: list[dict] = []
    for batch_number, batch in enumerate(batches, start=1):
        prompt = make_batch_prompt(prompt_template, schema, batch, inventory)
        prompt_file = prompt_dir / f"batch-{batch_number:03}.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        allowed_paths = {segment.path for segment in batch}

        if args.dry_run:
            continue

        raw_response = call_llm(prompt, settings, schema, args.provider)
        response_file = response_dir / f"batch-{batch_number:03}.txt"
        response_file.write_text(raw_response, encoding="utf-8")
        result = parse_json_response(raw_response)
        validate_analysis(result, known_symbols, allowed_paths)
        findings.append(result)

    if not args.dry_run:
        if findings and any(item["patterns"] for item in findings):
            consolidation_prompt = make_consolidation_prompt(
                schema,
                findings,
                inventory,
            )
            (prompt_dir / "consolidation.txt").write_text(
                consolidation_prompt,
                encoding="utf-8",
            )
            raw_final = call_llm(
                consolidation_prompt,
                settings,
                schema,
                args.provider,
            )
            (response_dir / "consolidation.txt").write_text(
                raw_final,
                encoding="utf-8",
            )
            analysis = parse_json_response(raw_final)
        else:
            analysis = {"patterns": []}

        validate_analysis(analysis, known_symbols)
        (run_dir / "pattern_analysis.json").write_text(
            json.dumps(analysis, indent=2),
            encoding="utf-8",
        )
        print(json.dumps(analysis, indent=2))

    (run_dir / "run_metadata.json").write_text(
        json.dumps(
            {
                "provider": args.provider,
                "model": settings["model"],
                "source_directory": str(source_dir),
                "source_file_count": len(modules),
                "source_line_count": inventory["total_line_count"],
                "batch_count": len(batches),
                "max_batch_chars": args.max_batch_chars,
                "dry_run": args.dry_run,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved {'dry-run prompts' if args.dry_run else 'analysis'}: {run_dir}")


if __name__ == "__main__":
    main()
