#!/usr/bin/env bash
set -euo pipefail
stage="$1"
source="$2"
vehicle="$3"
godot="$4"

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
