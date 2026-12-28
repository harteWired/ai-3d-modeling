#!/usr/bin/env bash
# b123d.sh — build a build123d design, then gate it on its LOCKED geometry tests.
#   bin/b123d.sh <design>      e.g. bin/b123d.sh humidity-output-v2
# Model:   designs/<design>/build123d/<design_with_underscores>.py
# Outputs: designs/<design>/build123d/output/<design>.{step,stl} + build-report.json
set -uo pipefail
design="${1:-}"; [ -n "$design" ] || { echo "usage: $0 <design>"; exit 3; }
root="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || exit 3
model="$root/designs/$design/build123d/${design//-/_}.py"
[ -f "$model" ] || { echo "ERR:model-missing ($model)"; exit 3; }
out="$root/designs/$design/build123d/output"
"$root/.venv/bin/python" "$model" > /dev/null
brc=$?; [ "$brc" -eq 0 ] || { echo "ERR:build-failed rc=$brc ($model)"; exit 3; }
echo "BUILT $design -> $out"
exec "$root/bin/geomtest.sh" "$design" "$out/$design.stl" "$out/$design.step"
