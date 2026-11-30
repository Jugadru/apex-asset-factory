#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 3 || $# -gt 4 || (${4:-} != "" && ${4:-} != "--gpu") ]]; then
    echo "Usage: $0 NEW_OUTPUT_DIR /path/to/blender /path/to/godot [--gpu]" >&2
    exit 2
fi
asset="${APEX_VEHICLE:-gt}"
case "$asset" in gt|monoposto-2012|monoposto-moderno|endurance) ;; *) echo "Unknown vehicle profile: $asset" >&2; exit 2 ;; esac
source_dir="$(cd "$(dirname "$0")" && pwd)"
blender_bin="$(realpath "$2")"
godot_bin="$(realpath "$3")"
mkdir "$1"
out="$(realpath "$1")"
mkdir -p "$out"/{logs,reports,godot/assets}

{
    "$blender_bin" --version
    "$godot_bin" --version
    sha256sum "$blender_bin" "$godot_bin"
    uname -mr
    lscpu | sed -n '/^CPU(s):/p; /^Model name:/p'
} > "$out/logs/environment.log"

python3 "$source_dir/textures.py" "$out/textures" --asset "$asset"
cp "$source_dir/godot/"{project.godot,gt_vehicle.gd,fixture.gd,preserve_authored_mesh.gd} "$out/godot/"
cp "$source_dir/../tools/asset_factory/explicit_lod_controller.gd" "$out/godot/"
cp "$source_dir/godot/legacy-$asset-contract.json" "$out/godot/"
cp "$out/textures/livery-ember.png" "$out/godot/assets/"
for level in 0 1 2 3; do
    render=()
    if [[ $level == 0 ]]; then render+=(--render); fi
    "$blender_bin" --background --factory-startup --threads "${APEX_BLENDER_THREADS:-8}" \
        --python-exit-code 1 --python "$source_dir/build.py" -- "$out" "$level" --asset "$asset" "${render[@]}" > "$out/logs/blender-build-lod$level.log" 2>&1
    "$blender_bin" --background --factory-startup --threads 4 \
        --python-exit-code 1 --python "$source_dir/audit.py" -- "$out" "$level" --asset "$asset" > "$out/logs/blender-audit-lod$level.log" 2>&1
    cp "$source_dir/godot/import-profile.txt" "$out/godot/assets/apex-$asset-lod$level.glb.import"
done

"$blender_bin" --background --factory-startup --threads 4 \
    --python-exit-code 1 --python "$source_dir/motion_audit.py" -- "$out" --asset "$asset" > "$out/logs/blender-wheel-motion.log" 2>&1
"$godot_bin" --headless --editor --path "$out/godot" --import > "$out/logs/godot-import.log" 2>&1
"$godot_bin" --headless --path "$out/godot" --script fixture.gd -- "$out" > "$out/logs/godot-native.log" 2>&1

if [[ ${4:-} == "--gpu" ]]; then
    "$source_dir/benchmark.sh" "$out" "$godot_bin"
fi
