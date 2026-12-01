#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
results="$(realpath "$1")"
blender="$(realpath "$2")"
godot="$(realpath "$3")"
vehicles="$(python3 "$repo/next_gen/fleet.py" names)"
for vehicle in $vehicles; do
    stage="$results/$vehicle"
    cp "$repo/next_gen/godot/transition_probe.gd" "$stage/godot/"
    "$godot" --headless --path "$stage/godot" --script transition_probe.gd -- "$stage/reports/transition.json" "$vehicle" > "$stage/logs/transition.log" 2>&1
    scratch="$(mktemp -d)"
    for level in 0 1 2 3; do
        stem="apex-$vehicle-lod$level"
        for trial in a b; do
            "$blender" -b "$stage/$stem.blend" --factory-startup -t 4 --python-exit-code 1 \
                --python "$repo/next_gen/export_probe.py" -- "$scratch/$stem-$trial.glb" > "$stage/logs/export-$level-$trial.log" 2>&1
        done
        status=PASS
        if ! cmp -s "$scratch/$stem-a.glb" "$scratch/$stem-b.glb"; then status=FAIL; fi
        printf '%s %s\n' "$level" "$status"
        sha256sum "$scratch/$stem-"?.glb
    done > "$stage/reports/re-export.txt"
done
