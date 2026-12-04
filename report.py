"""Aggregate every run under runs/ into the tables for the final report.

    python report.py [--runs runs] [--out report]

Writes report/RESULTS.md (all tables, in Markdown) and report/*.csv (the same tables as data).
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def read_rows(run_dir):
    path = run_dir / "runs.csv"
    if not path.exists():
        return []
    with path.open() as f:
        return list(csv.DictReader(f))


def truthy(value):
    return str(value).lower() in ("true", "1", "yes")


def num(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def write_csv(path, headers, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def invalid_kind(reason):
    reason = (reason or "").lower()
    for key, kind in (("no answer", "no answer"), ("no ```python", "no code"), ("no new version", "target missing"),
                      ("syntax", "syntax error"), ("signature", "signature changed"),
                      ("not defined", "undefined names"), ("import", "package does not import"),
                      ("defined twice", "duplicate definition"), ("no longer exists", "target missing"),
                      ("changed by an earlier step", "skipped")):
        if key in reason:
            return kind
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=Path, default=Path(__file__).resolve().parent / "runs")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "report")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    runs = sorted(d for d in args.runs.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "meta.json").exists())
    md = ["# Pipeline results", ""]

    # 1. one row per run
    headers = ["Run", "Model", "Start", "Order", "Targets", "Steps kept", "Patterns kept", "Attempts",
               "LLM calls kept/total", "Tokens in", "Tokens out", "LLM min", "Gate min", "Final behavior preserved"]
    rows, all_rows = [], []
    for run in runs:
        meta = json.loads((run / "meta.json").read_text())
        data = read_rows(run)
        all_rows += data
        attempts = [r for r in data if r["label"] != "SKIPPED"]
        kept = [r for r in attempts if truthy(r["accepted"])]
        plan = json.loads((run / "stage1" / "plan.json").read_text()) if (run / "stage1" / "plan.json").exists() else {}
        final = json.loads((run / "final" / "evidence.json").read_text()) if (run / "final" / "evidence.json").exists() else {}
        rows.append([run.name, meta["model"], meta["start"], meta["order"], len(plan.get("plan", [])), len(kept),
                     len({r["pattern"] for r in kept}), len(attempts), f"{len(kept)}/{len(attempts)}",
                     int(sum(num(r["input_tokens"]) for r in attempts)),
                     int(sum(num(r["output_tokens"]) for r in attempts)),
                     round(sum(num(r["llm_seconds"]) for r in attempts) / 60, 1),
                     round(sum(num(r["gate_seconds"]) for r in attempts) / 60, 1),
                     final.get("behavior_preserved", "-")])
    md += ["## Runs", "", table(headers, rows), ""]
    write_csv(args.out / "runs_overview.csv", headers, rows)

    # 2. per pattern and model
    by = defaultdict(list)
    for r in all_rows:
        if r["label"] != "SKIPPED":
            by[(r["model"], r["start"], r["pattern"])].append(r)
    headers = ["Model", "Start", "Pattern", "Steps tried", "Steps kept", "Kept on 1st attempt", "Attempts",
               "REFACTORING", "NO STRUCTURAL GAIN", "NOT A REFACTORING", "INVALID"]
    rows = []
    for (model, start, pattern), items in sorted(by.items()):
        steps = {(r["run"], r["step"]) for r in items}
        kept = [r for r in items if truthy(r["accepted"])]
        labels = Counter(r["label"] for r in items)
        rows.append([model, start, pattern, len(steps), len(kept), sum(r["attempt"] == "1" for r in kept), len(items),
                     labels["REFACTORING"], labels["NO STRUCTURAL GAIN"], labels["NOT A REFACTORING"],
                     labels["INVALID"]])
    md += ["## By pattern", "", "Labels count attempts; a step can take up to three attempts.", "",
           table(headers, rows), ""]
    write_csv(args.out / "by_pattern.csv", headers, rows)

    # 3. gate comparison: what a tests-only gate would have accepted
    gated = [r for r in all_rows if r["tests_only_pass"] != ""]
    false_accepts = [r for r in gated if truthy(r["tests_only_pass"]) and not truthy(r["behavior_preserved"])]
    caught = Counter()
    for r in false_accepts:
        if num(r["traces_identical"], 15) < 15:
            caught["15 scenarios"] += 1
        if num(r["recording_differences"]) != 0:
            caught["recording"] += 1
        if num(r["targeted_regressions"]) > 0:
            caught["targeted tests"] += 1
    headers = ["Candidates that ran the gate", "Passed the test suite", "Behavior preserved (full gate)",
               "Tests-only false accepts", "Caught by scenarios", "Caught by recording", "Caught by targeted tests"]
    rows = [[len(gated), sum(truthy(r["tests_only_pass"]) for r in gated),
             sum(truthy(r["behavior_preserved"]) for r in gated), len(false_accepts), caught["15 scenarios"],
             caught["recording"], caught["targeted tests"]]]
    md += ["## Gate comparison", "", "A tests-only gate accepts a candidate when no previously passing test fails. "
           "A false accept is a candidate it would have accepted although the full gate found a behavior change.",
           "", table(headers, rows), ""]
    if false_accepts:
        md += [table(["Run", "Step", "Attempt", "Pattern", "Function", "Scenarios identical", "Recording diffs",
                      "Targeted regressions"],
                     [[r["run"], r["step"], r["attempt"], r["pattern"], r["function"], r["traces_identical"],
                       r["recording_differences"], r["targeted_regressions"]] for r in false_accepts]), ""]
    write_csv(args.out / "gate_comparison.csv", headers, rows)

    # 4. failure types
    kinds = Counter()
    for r in all_rows:
        if r["label"] == "INVALID":
            kinds["invalid: " + invalid_kind(r["invalid_reason"])] += 1
        elif r["label"] in ("NOT A REFACTORING", "NO STRUCTURAL GAIN"):
            kinds[r["label"].lower()] += 1
    headers = ["Failure type", "Attempts"]
    rows = sorted(kinds.items(), key=lambda kv: -kv[1])
    md += ["## Why attempts failed", "", table(headers, rows), ""]
    write_csv(args.out / "failures.csv", headers, rows)

    # 5. kept steps, target metrics
    headers = ["Run", "Pattern", "Function", "Attempt", "CCN before", "CCN after", "Cognitive before",
               "Cognitive after", "Lines before", "Lines after", "New functions", "Max CCN of new code"]
    rows = [[r["run"], r["pattern"], r["function"], r["attempt"], r["target_ccn_before"], r["target_ccn_after"],
             r["target_cognitive_before"], r["target_cognitive_after"], r["target_nloc_before"],
             r["target_nloc_after"], r["new_functions"], r["new_max_ccn"]]
            for r in all_rows if truthy(r["accepted"])]
    md += ["## Kept steps: the target before and after", "", table(headers, rows), ""]
    write_csv(args.out / "kept_steps.csv", headers, rows)

    # 6. package metrics per run
    keys = ["functions", "nloc", "avg_ccn", "max_ccn", "fns_ccn_gt10", "fns_ccn_gt15", "avg_cognitive",
            "fns_cognitive_gt15"]
    skeys = ["avg_mi", "duplication_pct", "avg_instability", "classes_lcom4_gt1", "pylint_smells_total"]
    headers = ["Run", "Metric", "Start", "Final", "Change"]
    rows = []
    for run in runs:
        path = run / "final" / "package_metrics.json"
        if not path.exists():
            continue
        pm = json.loads(path.read_text())
        for k in keys:
            a, b = pm["start"].get(k), pm["final"].get(k)
            rows.append([run.name, k, a, b, round(b - a, 3) if isinstance(a, (int, float)) and b is not None else ""])
        for k in skeys:
            a, b = pm["start_structural"].get(k), pm["final_structural"].get(k)
            if a is not None:
                rows.append([run.name, k, a, b, round(b - a, 3) if isinstance(b, (int, float)) else ""])
    md += ["## Package metrics, start against final", "", table(headers, rows), ""]
    write_csv(args.out / "package_metrics.csv", headers, rows)

    (args.out / "RESULTS.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
