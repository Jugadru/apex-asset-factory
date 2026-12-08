#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# -ne 3 ]]; then
    echo "Usage: $0 RESULTS BLENDER GODOT" >&2
    exit 2
fi
results="$(realpath "$1")"
blender="$(realpath "$2")"
godot="$(realpath "$3")"
vehicles="$(python3 "$repo/next_gen/fleet.py" names)"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
failed=0
for vehicle in $vehicles; do
    stage="$results/$vehicle"
    cp "$repo/next_gen/godot/transition_probe.gd" "$stage/godot/"
    "$godot" --headless --path "$stage/godot" --script transition_probe.gd -- "$stage/reports/transition.json" "$vehicle" > "$stage/logs/transition.log" 2>&1
    if grep -Eq '(^|[[:space:]])(SCRIPT )?ERROR:' "$stage/logs/transition.log"; then
        exit 1
    fi
    for level in 0 1 2 3; do
        stem="apex-$vehicle-lod$level"
        approved="$stage/godot/assets/$stem.glb"
        [[ -f "$approved" && ! -L "$approved" && -s "$approved" ]]
        expected="$(sha256sum "$approved" | cut -d ' ' -f 1)"
        # The bridge receipt binds the staged copy to the verified release manifest.
        python3 - "$stage/reports/bridge.json" "$level" "$stem" "$expected" <<'PY'
import json, sys
from pathlib import Path
receipt = json.loads(Path(sys.argv[1]).read_text())
level, stem, expected = int(sys.argv[2]), sys.argv[3], sys.argv[4]
rows = receipt.get("levels", [])
if (receipt.get("portable") != "BYTE_IDENTICAL" or len(rows) != 4
        or rows[level].get("level") != level
        or rows[level].get("path") != f"godot/assets/{stem}.glb"
        or rows[level].get("sha256") != expected):
    raise SystemExit("Staged source does not match bridge receipt")
PY
        for trial in a b; do
            "$blender" -b "$stage/$stem.blend" --factory-startup -t 4 --python-exit-code 1 \
                --python "$repo/next_gen/export_probe.py" -- "$scratch/$stem-$trial.glb" > "$stage/logs/export-$level-$trial.log" 2>&1
        done
        status=PASS
        if ! cmp -s "$scratch/$stem-a.glb" "$scratch/$stem-b.glb" ||
           ! cmp -s "$approved" "$scratch/$stem-a.glb" ||
           [[ "$(sha256sum "$approved" | cut -d ' ' -f 1)" != "$expected" ]]; then
            status=FAIL
            failed=1
        fi
        printf '%s %s\n' "$level" "$status"
        sha256sum "$scratch/$stem-"?.glb "$approved"
    done > "$stage/reports/re-export.txt"
done
exit "$failed"
