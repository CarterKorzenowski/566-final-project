#!/usr/bin/env bash
# Live demo: original smolagents vs the version Codex refactored (run codex-baseline).
#   bash demo.sh          about 1 minute plus talking; press Enter between parts
#   bash demo.sh full     the whole test suite on both versions, at the same time
#   bash demo.sh old      part 2 on the original code only
#   bash demo.sh new      part 2 on the refactored code only
#   AUTO=1 bash demo.sh   no pauses (for rehearsing)
# PY=/path/to/python bash demo.sh uses another Python that has smolagents' test dependencies.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "${PY:-}" ]; then   # the environment from README step 3, or the one on the Mac where we ran the project
  PY=$HERE/.venv/bin/python
  [ -x "$PY" ] || PY=$HOME/cis566-final/smolagents/.venv/bin/python
fi
[ -x "$PY" ] || { echo "The Python environment is missing. Do the setup in README.md first."; exit 1; }
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
OUT=$(mktemp -d)
say()  { printf '\n\033[1;36m=== %s ===\033[0m\n' "$*"; }
wait_() { [ -n "${AUTO:-}" ] || { printf '\n(press Enter) '; read -r _; }; }
on()   { local v=$1; shift; (cd "$HERE/$v" && PYTHONPATH="$HERE/$v/src" "$PY" "$@"); }
tests() { local v=$1; shift; on "$v" -m pytest -q -p no:cacheprovider -p pytest_datadir.plugin -p pytest_timeout -p anyio --timeout 120 "$@"; }

for v in original refactored; do   # make sure each side really uses its own code
  on $v -c "import smolagents,sys; sys.exit('/$v/src/' not in smolagents.__file__)" || { echo "wrong smolagents for $v"; exit 1; }
done

case "${1:-}" in   # part 2 on one version only, for two terminals side by side
  old) say "ORIGINAL smolagents";   on original   "$HERE/agent_demo.py"; exit ;;
  new) say "REFACTORED smolagents"; on refactored "$HERE/agent_demo.py"; exit ;;
esac

if [ "${1:-}" = full ]; then
  say "Full test suite on both versions (about 4 to 5 minutes)"
  for v in original refactored; do
    tests $v tests --ignore=tests/test_all_docs.py --ignore=tests/test_vision_web_browser.py > "$OUT/$v.txt" 2>&1 &
  done; wait
  for v in original refactored; do
    printf '%-11s %s\n' $v "$(tail -1 "$OUT/$v.txt")"
    grep -E '^(FAILED|ERROR) ' "$OUT/$v.txt" | sed 's/ - .*//' | sort > "$OUT/$v.failed"
  done
  if ! grep -q ' passed' "$OUT/original.txt" || ! grep -q ' passed' "$OUT/refactored.txt"; then echo "A test run did not finish: see $OUT"; exit 1; fi
  if diff "$OUT/original.failed" "$OUT/refactored.failed"; then echo "The same tests fail on both versions, so the refactoring broke none of them."
  else echo "DIFFERENT failures (see above)"; fi
  exit
fi

say "1. Structure: complexity of the two worst functions"
for v in original refactored; do
  on $v -m lizard src/smolagents/local_python_executor.py src/smolagents/serialization.py 2>/dev/null |
    awk -v v=$v '/ (evaluate_ast|to_json_safe)@/ && !seen[$6]++ {split($6,n,"@"); printf "%-11s %-14s complexity %2d, %3d lines\n", v, n[1], $2, $5}'
done
wait_

say "2. Behavior: the same agent task on both versions"
for v in original refactored; do on $v "$HERE/agent_demo.py" > "$OUT/$v.agent" 2>&1 || { cat "$OUT/$v.agent"; exit 1; }; done
echo "--- original"; cat "$OUT/original.agent"; echo; echo "--- refactored"; cat "$OUT/refactored.agent"
if diff "$OUT/original.agent" "$OUT/refactored.agent"; then printf '\nIDENTICAL output\n'; else printf '\nDIFFERENT output\n'; fi
wait_

say "3. Live tests of the interpreter and serializer, one version after the other (about 20 s each)"
echo "(2 tests are left out: they expect an older pandas error message and fail on the original too)"
for v in original refactored; do
  echo "--- $v"; tests $v tests/test_local_python_executor.py tests/test_serialization.py -k "not pandas_exceptions" -o addopts= --disable-warnings
done
wait_

say "4. What the tests missed:  a = [1, 2];  [*a, 3]"
for v in original refactored; do printf '%-11s ' $v; on $v "$HERE/bug_demo.py"; done
echo "Plain Python gives [1, 2, 3]: the original was already wrong here, but the refactored version crashes."
