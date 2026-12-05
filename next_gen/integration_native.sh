#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$repo/tools"
export __GL_SYNC_TO_VBLANK=0
if [[ $# -ne 4 ]]; then
    echo "Usage: $0 PACKAGES NEW_OUTPUT BLENDER GODOT (full fleet only)" >&2
    exit 2
fi
packages="$(realpath "$1")"
mkdir "$2"
out="$(realpath "$2")"
blender="$(realpath "$3")"
godot="$(realpath "$4")"
pairs="$(python3 "$repo/next_gen/fleet.py" pairs)"
for pair in $pairs; do
    vehicle="${pair%:*}"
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
    "$repo/next_gen/capture_equivalence.sh" "$stage" "$source" "$vehicle" "$godot"
done
"$repo/next_gen/reproducibility.sh" "$out" "$blender" "$godot"
"$repo/next_gen/portable_scene.sh" "$out" "$godot"
"$repo/next_gen/verify_bundled.sh" "$out" "$godot"
python3 "$repo/next_gen/equivalence.py" "$out"
