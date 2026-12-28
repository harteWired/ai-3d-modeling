#!/usr/bin/env bash
# geomtest.sh — run a design's LOCKED geometry tests from the APPROVED git tag.
#
#   bin/geomtest.sh <design> <stl> [<step>]
#
# The checker (python/geomtest.py) and the test file (geometry-tests/<design>.json)
# are read from tag `geomtest-approved/<design>`, NEVER from the working tree. So a
# modeler who edits either file to make a failing part pass changes nothing that
# runs: the approved copy executes, and the edit is reported as DRIFT (exit 4).
# Changing a test is an APPROVAL act = moving the tag (reviewer, not modeler).
#
# Exit: 0 pass · 1 a check FAILED · 3 could not run · 4 passed, but the working
# tree's test/checker differs from the approved copy (needs review/re-approval).
#
# ⚠ HONEST LIMIT: every agent runs as uid `fleet`, so this is TAMPER-EVIDENT, not
# tamper-proof — anyone can move a local tag or edit this script. What it buys:
# weakening a test can no longer happen as a side effect of "fixing the part";
# it requires a deliberate, visible tag move (and a force-push for a pushed tag).
set -uo pipefail

design="${1:-}"; stl="${2:-}"; step="${3:-}"
[ -n "$design" ] && [ -n "$stl" ] || { echo "usage: $0 <design> <stl> [<step>]"; echo "ERR:usage"; exit 3; }
root="$(git -C "$(dirname "$0")" rev-parse --show-toplevel 2>/dev/null)" || { echo "ERR:not-in-repo"; exit 3; }
py="$root/.venv/bin/python"
[ -x "$py" ] || { echo "ERR:no-venv ($py)"; exit 3; }
[ -f "$stl" ] || { echo "ERR:stl-missing ($stl)"; exit 3; }
[ -z "$step" ] || [ -f "$step" ] || { echo "ERR:step-missing ($step)"; exit 3; }

tag="geomtest-approved/$design"
sha="$(git -C "$root" rev-parse -q --verify "refs/tags/$tag^{commit}")" \
  || { echo "ERR:no-approved-tests — tag $tag does not exist; tests gate only once approved (tagged)"; exit 3; }

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
checker_path="python/geomtest.py"
tests_path="geometry-tests/$design.json"
git -C "$root" show "$sha:$checker_path" > "$tmp/geomtest.py" 2>/dev/null \
  || { echo "ERR:checker-absent-at-approved-tag ($tag)"; exit 3; }
git -C "$root" show "$sha:$tests_path" > "$tmp/tests.json" 2>/dev/null \
  || { echo "ERR:tests-absent-at-approved-tag ($tag:$tests_path)"; exit 3; }

echo "APPROVED $tag -> ${sha:0:12}  (checker + tests executed from the tag, not the working tree)"
drift=0
for f in "$checker_path" "$tests_path" "bin/geomtest.sh"; do
  approved="$(git -C "$root" rev-parse -q --verify "$sha:$f" 2>/dev/null || echo ABSENT)"
  if [ -f "$root/$f" ]; then working="$(git -C "$root" hash-object "$root/$f")"; else working="ABSENT"; fi
  if [ "$approved" != "$working" ]; then
    echo "DRIFT: working-tree $f (${working:0:12}) != approved (${approved:0:12}) — NOT what ran; re-approval needed"
    drift=1
  fi
done

args=("$tmp/tests.json" --stl "$(realpath "$stl")")
[ -n "$step" ] && args+=(--step "$(realpath "$step")")
( cd "$tmp" && "$py" -I "$tmp/geomtest.py" "${args[@]}" )
rc=$?
if [ "$rc" -eq 0 ] && [ "$drift" -eq 1 ]; then
  echo "RESULT: PASS against APPROVED tests, but DRIFT present -> exit 4"
  exit 4
fi
exit "$rc"
