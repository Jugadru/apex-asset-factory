#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$repo/tools"
packages="$(realpath "$1")"
mkdir -p "$2"
out="$(realpath "$2")"
godot="$(realpath "$3")"
if [[ "$("$godot" --version)" != 4.7.2.stable.official.ed1daf0bf ]]; then
    echo "The pixel baseline requires the pinned Godot 4.7.2 build" >&2
    exit 1
fi

for pair in gt:APEX-GT-RC3 monoposto-2012:APEX-2012-C02 monoposto-moderno:APEX-MODERNO-M01; do
    vehicle="${pair%:*}"
    source="$packages/${pair#*:}"
    stage="$out/$vehicle"
    python3 "$repo/next_gen/integrate.py" "$packages" "$stage" "$vehicle"
    "$godot" --headless --editor --import --path "$stage/godot" > "$stage/logs/import.log" 2>&1
    if rg -n '(^|[[:space:]])(SCRIPT )?ERROR:' "$stage/logs/import.log"; then
        exit 1
    fi
    "$godot" --headless --path "$stage/godot" --script fixture.gd -- "$stage" > "$stage/logs/native.log" 2>&1
    "$repo/next_gen/capture_equivalence.sh" "$stage" "$source" "$vehicle" "$godot"
done
"$repo/next_gen/portable_scene.sh" "$out" "$godot"
"$repo/next_gen/verify_bundled.sh" "$out" "$godot"
python3 "$repo/next_gen/equivalence.py" "$out"
