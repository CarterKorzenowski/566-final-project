#!/usr/bin/env bash
# Part 2 of the demo with a real LLM instead of scripted replies.
#   bash demo_llm.sh qwen         Qwen 7B on both versions, one after the other
#   bash demo_llm.sh codex        gpt-6-luna (Codex) on both versions
#   bash demo_llm.sh qwen old     only the original smolagents   (also: codex old)
#   bash demo_llm.sh qwen new     only the refactored smolagents (also: codex new)
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "${PY:-}" ]; then   # the environment from README step 3, or the one on the Mac where we ran the project
  PY=$HERE/.venv/bin/python
  [ -x "$PY" ] || PY=$HOME/cis566-final/smolagents/.venv/bin/python
fi
usage() { sed -n '3,6s/^# *//p' "$0"; exit 1; }
[ -x "$PY" ] || { echo "The Python environment is missing. Do the setup in README.md first."; exit 1; }
LLM=${1:-}
case "${2:-both}" in old) VERSIONS=original ;; new) VERSIONS=refactored ;; both) VERSIONS="original refactored" ;; *) usage ;; esac
case "$LLM" in
  qwen)
    curl -s -m 5 http://localhost:11434/api/tags | grep -q "\"${QWEN_MODEL:-qwen2.5-coder:7b}\"" || {
      echo "Qwen is not ready. Start Ollama in another Terminal window:  ollama serve"
      echo "If the model is missing:  ollama pull ${QWEN_MODEL:-qwen2.5-coder:7b}"; exit 1; } ;;
  codex)
    command -v codex >/dev/null || { echo "The Codex CLI is not installed."; exit 1; }
    codex login status >/dev/null 2>&1 || { echo "Log in first:  codex login"; exit 1; } ;;
  *) usage ;;
esac
export PYTHONDONTWRITEBYTECODE=1
status=0
for v in $VERSIONS; do
  printf '\n\033[1;36m=== %s smolagents with %s ===\033[0m\n' "$(echo $v | tr a-z A-Z)" "$LLM"
  (cd "$HERE/$v" && PYTHONPATH="$HERE/$v/src" "$PY" -c "import smolagents,sys; sys.exit('/$v/src/' not in smolagents.__file__)") || { echo "wrong smolagents for $v"; exit 1; }
  (cd "$HERE/$v" && PYTHONPATH="$HERE/$v/src" "$PY" "$HERE/agent_llm.py" "$LLM") || status=1
done
exit $status
