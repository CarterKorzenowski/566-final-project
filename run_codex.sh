#!/usr/bin/env bash
# All Codex runs of the final phase, with the model pinned to gpt-6-luna, then the report.
# Usage: bash run_codex.sh                        (sets everything up in ~/cis566-codex the first time, then runs)
#        bash run_codex.sh <smolagents_repo>      (uses a checkout that setup.sh already created)
#
# Runs one after another, never in parallel: they share the smolagents repo, its working tree and the gate.
# A run that already has runs/<name>/summary.md is skipped, so the script can be restarted after an interruption.
# After each run a WARNING is printed if Codex itself errored (llm_error.txt, e.g. a usage limit) in any attempt.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
if ! command -v codex >/dev/null; then
  echo "Error: the Codex CLI is not installed. See 'Requirements' in README.md." >&2; exit 1
fi
if [ $# -ge 1 ]; then
  REPO=$(cd "$1" && pwd) || exit 1
else
  WORK=${WORK:-$HOME/cis566-codex}
  if ! "$WORK/smolagents/.venv/bin/python" -c "import smolagents, lizard, radon, cognitive_complexity" 2>/dev/null; then
    echo "== first run: setting up $WORK"
    bash "$HERE/setup.sh" "$WORK" || exit 1
  fi
  REPO=$(cd "$WORK/smolagents" && pwd) || exit 1
fi
PY=$REPO/.venv/bin/python
export PATH=$REPO/.venv/bin:$PATH
MODEL=${MODEL:-codex:gpt-6-luna}     # override with MODEL=codex (the CLI's default model) or another codex:<model>
cd "$HERE"

run() {  # name, then the rest of the arguments
  local name=$1; shift
  if [ -f "runs/$name/summary.md" ]; then echo "== $name already done"; return; fi
  rm -rf "runs/$name"; git -C "$REPO" branch -D "run/$name" -q 2>/dev/null
  echo "== $name ($(date))"
  "$PY" run_pipeline.py --repo "$REPO" --name "$name" --model "$MODEL" "$@" > "runs/$name.log" 2>&1
  echo "   finished ($(date)): $(grep -E 'done in' "runs/$name.log" | tail -1)"
  local errs
  errs=$(ls runs/"$name"/step*/attempt*/llm_error.txt 2>/dev/null | wc -l | tr -d ' ')
  if [ "$errs" != "0" ]; then
    echo "   WARNING: $name has $errs attempt(s) with llm_error.txt: Codex itself errored, not the code it wrote"
  fi
}

mkdir -p runs
# main runs: one from the original code, one from the team's hand-refactored code
run codex-baseline            --start baseline
run codex-hand                --start hand
# order experiment: the same targets, patterns in reverse priority
run codex-baseline-reversed   --start baseline --plan runs/codex-baseline/stage1/plan.json --order reversed
run codex-hand-reversed       --start hand     --plan runs/codex-hand/stage1/plan.json     --order reversed
# repeatability: the same checklist again (stage-2 variance) and a fresh stage 1 (whole-pipeline variance)
run codex-baseline-repeat     --start baseline --plan runs/codex-baseline/stage1/plan.json
run codex-baseline-rep2       --start baseline
run codex-hand-rep2           --start hand
# second round: stage 1 again on Codex's own refactored code
run codex-baseline-round2     --start run/codex-baseline
# Codex on the checklist that Qwen 2.5-Coder 7B picked (target choice vs. rewriting ability)
run codex-on-qwen7b-plan      --start baseline --plan plans/qwen7b-baseline-plan.json
# MultiStepAgent.run alone, after the fix to the code-block parser in pipeline/stage2.py
run codex-hand-runfix         --start hand     --plan plans/codex-hand-multistep-run.json

"$PY" report.py
echo "Report: $HERE/report/RESULTS.md"
