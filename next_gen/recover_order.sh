#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
results="$(realpath "$1")"
godot="$(realpath "$2")"
for vehicle in gt monoposto-2012 monoposto-moderno; do
    stage="$results/$vehicle"
    cp "$repo/next_gen/godot/recover_order.gd" "$stage/godot/"
    cp "$repo/tools/asset_factory/native_index_order.gd" "$stage/godot/"
    for level in 0 1 2 3; do
        stem="apex-$vehicle-lod$level"
        "$godot" --headless --path "$stage/godot" --script recover_order.gd -- \
            "$stage/godot/assets/$stem.glb" "res://assets/$stem.glb" \
            "$stage/isolated/$stem-ordered.scn" "$stage/reports/index-$level.json" > "$stage/logs/index-$level.log" 2>&1
        if [[ -f "$stage/isolated/$stem-ordered.scn" ]]; then
            for replay in first repeat; do
                "$godot" --path "$stage/isolated" --resolution 1280x720 --script equivalence.gd -- \
                    "res://$stem-ordered.scn" load "$stage/captures/ab-$level-ordered-$replay.png" > "$stage/logs/ab-$level-ordered-$replay.log" 2>&1
            done
        fi
    done
done
