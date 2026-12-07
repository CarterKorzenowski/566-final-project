#!/usr/bin/env bash
# One-time setup on the machine that runs the pipeline (tested on macOS arm64 and Linux).
# Usage: bash setup.sh <work_dir> [python]
#   <work_dir>  where to put the smolagents checkout, e.g. ~/cis566-final
#   [python]    a Python 3.10-3.12 interpreter (default: python3.11 or python3.12 on PATH)
# Needs git, network access to PyPI, and about 3 GB of disk. Ollama is set up separately (see README).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd -P)
PROJECT_ROOT=$(git -C "$HERE" rev-parse --show-toplevel 2>/dev/null || echo "$HERE")   # $HERE: unpacked from a zip
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd -P)
mkdir -p "$1"
WORK=$(cd "$1" && pwd -P)
case "$WORK/" in
  "$PROJECT_ROOT/"*)
    echo "Error: work_dir must be outside this Git repository ($PROJECT_ROOT)." >&2
    echo "Choose a separate directory, e.g. ~/cis566-codex." >&2
    exit 1
    ;;
esac
PY=${2:-$(command -v python3.11 || command -v python3.12 || command -v python3.10 || command -v python3 || true)}
if ! "${PY:-python3}" -c 'import sys; sys.exit(not (3, 10) <= sys.version_info[:2] <= (3, 12))' 2>/dev/null; then
  echo "Error: Python 3.10, 3.11 or 3.12 is needed (found: ${PY:-none})." >&2
  echo "Install one, e.g. 'brew install python@3.12', then run this again." >&2
  exit 1
fi
BUNDLE=$HERE/codebase/smolagents-final.bundle

echo "== 1. Restore the code (branches: baseline, hand, and the hand-guided refactorings)"
if [ ! -d "$WORK/smolagents/.git" ]; then
  git clone -q "$BUNDLE" "$WORK/smolagents"
fi
cd "$WORK/smolagents"
git fetch -q "$BUNDLE" '+refs/heads/*:refs/remotes/origin/*'
for b in $(git for-each-ref --format='%(refname:strip=3)' refs/remotes/origin/ | grep -v '^HEAD$'); do
  git branch -q -f "$b" "origin/$b" 2>/dev/null || true
done
git checkout -q baseline
git branch --list

echo "== 2. Python environment in $WORK/smolagents/.venv (with $PY)"
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -e ".[toolkit,litellm,openai,mcp,telemetry]" "mcp<2" gradio docker ipython pandas \
  pytest pytest-datadir pytest-timeout python-dotenv rank-bm25 Wikipedia-API lizard radon pylint \
  cognitive_complexity ruff
.venv/bin/python -c "import smolagents, lizard, radon, cognitive_complexity; print('smolagents', smolagents.__version__)"
echo "Done. Run the pipeline with: $WORK/smolagents/.venv/bin/python $HERE/run_pipeline.py --repo $WORK/smolagents ..."
