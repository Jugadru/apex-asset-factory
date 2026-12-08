#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
results="$(realpath "$1")"
godot="$(realpath "$2")"
vehicles="$(python3 "$repo/next_gen/fleet.py" names)"
for vehicle in $vehicles; do
    stage="$results/$vehicle"
    isolated="$stage/isolated"
    cp "$repo/next_gen/godot/fixture.gd" "$isolated/"
    cp "$stage/godot/legacy-$vehicle-contract.json" "$isolated/"
    mkdir -p "$isolated/assets"
    cp "$stage/godot/assets/livery-ember.png" "$isolated/assets/"
    "$godot" --headless --editor --import --path "$isolated" > "$stage/logs/bundled-import.log" 2>&1
    "$godot" --headless --path "$isolated" --script fixture.gd -- "$stage" native-suite > "$stage/logs/bundled.log" 2>&1
done
