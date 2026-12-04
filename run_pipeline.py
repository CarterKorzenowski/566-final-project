"""Two-stage LLM refactoring pipeline for smolagents (CIS 566 final phase).

    python run_pipeline.py --repo <smolagents checkout> --start baseline --model ollama:qwen2.5-coder:7b --name qwen7b-base

Stage 1 asks the model for a checklist of (pattern, function) pairs; stage 2 applies them one at a time with the
behavior gate between steps (see pipeline/stage2.py and pipeline/gate.py). Each run works on its own branch
`run/<name>`, starting from --start, and writes everything to runs/<name>/:

    stage1/        prompt, answer(s), plan.json (the checklist)
    stepNN-*/      for every step and attempt: prompt, answer, diff, gate outputs, metrics
    runs.csv       one row per attempt (the data behind every table in the report)
    final/         full validation of the final code (tests, 15 scenarios x 5, recording, package metrics)
    summary.md     what was kept, and the before/after metrics

Use --plan <plan.json> to reuse another run's checklist (same targets, e.g. for the order experiment or a second
model), and --order reversed to apply the patterns in reverse priority.
"""

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

from pipeline.common import ROOT, TOOLS, git, log, read_json, run, venv_python, write_json
from pipeline.gate import check_candidate, prepare_reference
from pipeline.llm import make_llm
from pipeline.metrics import package_summary
from pipeline.patterns import RANKED
from pipeline.stage1 import run_stage1
from pipeline.stage2 import run_stage2


def structural(repo, out):
    code, text, _ = run([venv_python(repo), TOOLS / "structural_metrics.py", "src/smolagents", "--out", out],
                        cwd=repo, timeout=1800)
    try:
        return read_json(out)["summary"]
    except (FileNotFoundError, ValueError, KeyError):
        return {}


def summary_md(name, meta, plan_result, kept, start_metrics, end_metrics, start_struct, end_struct, final_ev,
               seconds):
    lines = [f"# Run {name}", "",
             f"Model `{meta['model']}`, start `{meta['start']}`, pattern order: {', '.join(meta['order_list'])}.", "",
             f"Wall time {seconds / 60:.1f} min.", "", "## Stage 1 checklist", "",
             "| # | Pattern | Function | CCN | Kept |", "|---|---|---|---|---|"]
    kept_keys = {(k["file"], k["qualname"]): k for k in kept}
    for i, item in enumerate(plan_result["plan"], 1):
        k = kept_keys.get((item["file"], item["qualname"]))
        lines.append(f"| {i} | {item['pattern']} | `{item['file']}::{item['qualname']}` | {item['ccn']} | "
                     f"{'yes (attempt ' + str(k['attempts']) + ')' if k else 'no'} |")
    if plan_result.get("patterns_without_target"):
        lines += ["", f"Patterns the model found no target for: {', '.join(plan_result['patterns_without_target'])}."]
    patterns_kept = sorted({k["pattern"] for k in kept})
    lines += ["", f"**Patterns applied and kept: {len(patterns_kept)}** ({', '.join(patterns_kept) or 'none'}); "
              f"steps kept: {len(kept)} of {len(plan_result['plan'])}.", "",
              "## Final code against the start", "", "| Metric | Start | Final |", "|---|---|---|"]
    for key in start_metrics:
        lines.append(f"| {key} | {start_metrics[key]} | {end_metrics.get(key)} |")
    for key in ("avg_mi", "duplication_pct", "classes_lcom4_gt1", "avg_instability", "pylint_smells_total"):
        if key in start_struct:
            lines.append(f"| {key} | {start_struct[key]} | {end_struct.get(key)} |")
    lines += ["", "## Full validation of the final code", "",
              f"Tests passing {final_ev.get('tests_passed')} (start {final_ev.get('tests_passed_reference')}), "
              f"regressions {final_ev.get('test_regressions')}; scenarios identical "
              f"{final_ev.get('traces_identical')}/{final_ev.get('traces_total')}; recording differences "
              f"{final_ev.get('recording_differences')} of {final_ev.get('recording_cases')}; targeted regressions "
              f"{final_ev.get('targeted_regressions')}. Behavior preserved: **{final_ev.get('behavior_preserved')}**."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, required=True, help="smolagents checkout with a .venv inside")
    ap.add_argument("--start", default="baseline", help="branch to start from: baseline or hand")
    ap.add_argument("--model", required=True, help="ollama:<name> | codex | gemini:<name> | replay:<folder>")
    ap.add_argument("--name", help="run name (default: model + start)")
    ap.add_argument("--out", type=Path, default=ROOT / "runs")
    ap.add_argument("--plan", type=Path, help="reuse the checklist of another run (its stage1/plan.json)")
    ap.add_argument("--order", choices=["ranked", "reversed"], default="ranked")
    ap.add_argument("--max-repairs", type=int, default=2)
    ap.add_argument("--targets-per-pattern", type=int, default=2)
    ap.add_argument("--hotspots", type=int, default=15)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--num-ctx", type=int, default=32768)
    ap.add_argument("--seed", type=int, default=566)
    ap.add_argument("--stage1-only", action="store_true")
    ap.add_argument("--final-harness-runs", type=int, default=5)
    args = ap.parse_args()

    repo = args.repo.resolve()
    if git(repo, "status", "--porcelain", "--untracked-files=no").strip():
        sys.exit("The smolagents repository has uncommitted changes; commit or stash them first.")
    llm = make_llm(args.model, temperature=args.temperature, num_ctx=args.num_ctx, seed=args.seed)
    name = args.name or re.sub(r"[^A-Za-z0-9.-]+", "-", f"{llm.name}-{args.start}")
    run_dir = args.out / name
    run_dir.mkdir(parents=True, exist_ok=True)
    ref_dir = args.out / "_reference" / args.start
    order = RANKED if args.order == "ranked" else list(reversed(RANKED))
    meta = {"run": name, "model": llm.name, "start": args.start, "order": args.order, "order_list": order}
    write_json(run_dir / "meta.json", {**meta, "args": vars(args)})
    t0 = time.time()

    log(f"reference checks on '{args.start}' (cached after the first time)")
    prepare_reference(repo, args.start, ref_dir)
    start_commit = git(repo, "rev-parse", args.start).strip()
    branch = f"run/{name}"
    git(repo, "checkout", "-q", "--force", "-B", branch, start_commit)

    if args.plan:
        plan_result = read_json(args.plan)
        plan_result["plan"].sort(key=lambda item: order.index(item["pattern"]))
        write_json(run_dir / "stage1" / "plan.json", {**plan_result, "reused_from": str(args.plan)})
        log(f"stage 1: reusing {args.plan} ({len(plan_result['plan'])} targets)")
    else:
        plan_result = run_stage1(repo, llm, run_dir / "stage1", order=order, top=args.hotspots,
                                 per_pattern=args.targets_per_pattern)
    if args.stage1_only:
        return

    start_metrics = package_summary(repo)
    kept = run_stage2(repo, llm, plan_result["plan"], run_dir, ref_dir, meta, max_repairs=args.max_repairs)
    end_metrics = package_summary(repo)

    log("full validation of the final code")
    final_ev = check_candidate(repo, ref_dir, run_dir / "final", harness_runs=args.final_harness_runs)
    start_struct = read_json(ref_dir / "structural.json")["summary"] if (ref_dir / "structural.json").exists() else {}
    if not start_struct:
        git(repo, "checkout", "-q", "--force", start_commit)
        start_struct = structural(repo, ref_dir / "structural.json")
        git(repo, "checkout", "-q", "--force", branch)
    end_struct = structural(repo, run_dir / "final" / "structural.json")
    write_json(run_dir / "final" / "package_metrics.json",
               {"start": start_metrics, "final": end_metrics, "start_structural": start_struct,
                "final_structural": end_struct})
    seconds = time.time() - t0
    (run_dir / "summary.md").write_text(summary_md(name, meta, plan_result, kept, start_metrics, end_metrics,
                                                   start_struct, end_struct, final_ev, seconds))
    git(repo, "checkout", "-q", "--force", args.start)
    subprocess.run(["git", "-C", str(repo), "bundle", "create", str(run_dir / "final_code.bundle"),
                    f"{start_commit}..{branch}"], capture_output=True)
    log(f"done in {seconds / 60:.1f} min: {len(kept)} steps kept. See {run_dir / 'summary.md'}")


if __name__ == "__main__":
    main()
