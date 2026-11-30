#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$repo/tools"
export __GL_SYNC_TO_VBLANK=0
packages="$(realpath "$1")"
mkdir -p "$2"
out="$(realpath "$2")"
blender="$(realpath "$3")"
godot="$(realpath "$4")"
for pair in gt:APEX-GT-RC3 monoposto-2012:APEX-2012-C02 monoposto-moderno:APEX-MODERNO-M01; do
    vehicle="${pair%:*}"
    if [[ -n ${5:-} && $vehicle != "$5" ]]; then continue; fi
    source="$packages/${pair#*:}"
    stage="$out/$vehicle"
    python3 "$repo/next_gen/integrate.py" "$packages" "$stage" "$vehicle"
    for level in 0 1 2 3; do
        "$blender" -b --factory-startup -t 4 --python-exit-code 1 --python "$repo/next_gen/audit.py" -- "$stage" "$level" --asset "$vehicle" > "$stage/logs/blender-lod$level.log" 2>&1
    done
    "$blender" -b --factory-startup -t 4 --python-exit-code 1 --python "$repo/next_gen/motion_audit.py" -- "$stage" --asset "$vehicle" > "$stage/logs/blender-motion.log" 2>&1
    "$godot" --headless --editor --import --path "$stage/godot" > "$stage/logs/import.log" 2>&1
    "$godot" --headless --path "$stage/godot" --script fixture.gd -- "$stage" > "$stage/logs/native.log" 2>&1
    "$repo/next_gen/benchmark.sh" "$stage" "$godot"
    python3 "$repo/next_gen/summarize.py" "$stage"
    mkdir "$stage/isolated"
    cp "$stage/godot/"{project.godot,fixture.gd,gt_vehicle.gd,equivalence.gd,explicit_lod_controller.gd} "$stage/isolated/"
    for level in 0 1 2 3; do
        stem="apex-$vehicle-lod$level"
        "$godot" --headless --path "$stage/godot" --script equivalence.gd -- "res://assets/$stem.glb" persist "$stage/isolated/$stem.scn" > "$stage/logs/persist-$level.log" 2>&1
        for route in reference repeat portable editor native; do
            project="$stage/godot"
            mode=portable
            input="$stage/godot/assets/$stem.glb"
            case "$route" in
                reference|repeat) input="$source/godot/assets/$stem.glb" ;;
                editor) input="res://assets/$stem.glb"; mode=load ;;
                native) input="res://$stem.scn"; mode=load; project="$stage/isolated" ;;
            esac
            "$godot" --path "$project" --resolution 1280x720 --script equivalence.gd -- "$input" "$mode" "$stage/captures/ab-$level-$route.png" > "$stage/logs/ab-$level-$route.log" 2>&1
        done
    done
done
if [[ -z ${5:-} ]]; then
    "$repo/next_gen/reproducibility.sh" "$out" "$blender" "$godot"
    "$repo/next_gen/recover_order.sh" "$out" "$godot"
    "$repo/next_gen/portable_scene.sh" "$out" "$godot"
    "$repo/next_gen/verify_bundled.sh" "$out" "$godot"
fi
python3 "$repo/next_gen/equivalence.py" "$out"
