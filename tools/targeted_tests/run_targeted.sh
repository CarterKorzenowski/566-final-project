#!/usr/bin/env bash
# Run the targeted tests against every version and write one junit file per version.
# Usage: run_targeted.sh <smolagents_repo> <out_dir>
set -u
REPO=$1
OUT=$2
HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
mkdir -p "$OUT"
cd "$REPO" || exit 1
START=$(git rev-parse --abbrev-ref HEAD)
for VERSION in baseline:baseline R1:r1-model-adapters R2a1:r2-attempt1 R2a2:r2-attempt2 R3:r3-extract-persistence \
               R4a1:r4-attempt1 R4a2:r4-attempt2 R5:r5-executor-factory; do
  NAME=${VERSION%%:*}
  REF=${VERSION#*:}
  git checkout -q "$REF" || exit 1
  .venv/bin/python -m pytest "$HERE" -q -p no:cacheprovider -p pytest_timeout --timeout 120 -rN \
    --junitxml="$OUT/$NAME.xml" > "$OUT/$NAME.txt" 2>&1
  echo "$NAME: $(tail -1 "$OUT/$NAME.txt")"
done
git checkout -q "$START"
