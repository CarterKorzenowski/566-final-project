"""Print a progress bar for every run under runs/ (and the current step of the one that is running).

    python progress.py [runs_dir]
"""

import csv
import json
import sys
from pathlib import Path


def bar(done, total, width=20):
    filled = int(width * done / total) if total else 0
    return "#" * filled + "-" * (width - filled)


def main():
    runs_dir = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / "runs")
    for run in sorted(d for d in runs_dir.iterdir() if d.is_dir() and not d.name.startswith("_")):
        plan_file = run / "stage1" / "plan.json"
        total = len(json.loads(plan_file.read_text())["plan"]) if plan_file.exists() else 0
        rows = list(csv.DictReader((run / "runs.csv").open())) if (run / "runs.csv").exists() else []
        finished_steps = {r["step"] for r in rows if r["accepted"] == "True" or r["label"] == "SKIPPED"
                          or r["attempt"] == "3"}
        kept = sum(r["accepted"] == "True" for r in rows)
        if (run / "summary.md").exists():
            state = "done"
            finished = total
        elif not plan_file.exists():
            state = "stage 1 (picking targets)"
            finished = 0
        else:
            finished = len(finished_steps)
            current = max((int(r["step"]) for r in rows), default=0)
            state = f"step {min(finished + 1, total)} of {total}" if finished < total else "final validation"
            if rows and rows[-1]["step"] == str(current) and str(current) not in finished_steps:
                state += f" (attempt {int(rows[-1]['attempt']) + 1})"
        print(f"{run.name:32s} [{bar(finished, total)}] {finished}/{total} steps, {kept} kept  {state}")


if __name__ == "__main__":
    main()
