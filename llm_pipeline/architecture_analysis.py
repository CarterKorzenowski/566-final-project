import argparse
import json
from datetime import datetime
from pathlib import Path

try:
    from .source_inventory import inventory_as_dict
except ImportError:
    from source_inventory import inventory_as_dict


WORKSPACE = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze Python source structure without making model calls."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=WORKSPACE / "smolagents" / "src" / "smolagents",
    )
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=WORKSPACE / "llm_pipeline" / "runs",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_dir = args.source.resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    analysis = inventory_as_dict(source_dir)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = args.runs_dir.resolve() / timestamp
    run_dir.mkdir(parents=True, exist_ok=False)

    analysis_json = json.dumps(analysis, indent=2)
    (run_dir / "architecture_analysis.json").write_text(
        analysis_json,
        encoding="utf-8",
    )

    print(analysis_json)
    print(f"\nSaved run: {run_dir}")


if __name__ == "__main__":
    main()
