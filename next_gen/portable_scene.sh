#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
results="$(realpath "$1")"
godot="$(realpath "$2")"
vehicles="$(python3 "$repo/next_gen/fleet.py" names)"
for vehicle in $vehicles; do
    stage="$results/$vehicle"
    cp "$repo/next_gen/godot/equivalence.gd" "$stage/godot/"
    for level in 0 1 2 3; do
        stem="apex-$vehicle-lod$level"
        "$godot" --path "$stage/godot" --script equivalence.gd -- \
            "$stage/godot/assets/$stem.glb" persist-portable "$stage/isolated/$stem-portable.scn" > "$stage/logs/portable-scene-$level.log" 2>&1
        for route in portable-scene portable-scene-repeat; do
            "$godot" --path "$stage/isolated" --resolution 1280x720 --script equivalence.gd -- \
                "res://$stem-portable.scn" load "$stage/captures/ab-$level-$route.png" > "$stage/logs/ab-$level-$route.log" 2>&1
        done
    done
done
