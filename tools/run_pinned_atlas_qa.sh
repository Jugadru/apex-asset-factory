#!/usr/bin/env bash
# Use the original downloaded archives, without Work, CI, or a network.
set -euo pipefail
if [[ $# -lt 4 || $# -gt 5 ]]; then
  echo "Usage: bash tools/run_pinned_atlas_qa.sh BLENDER_TAR_XZ GODOT_ZIP NEW_WORKSPACE EXPECTED_COMMIT [2012|gt|endurance|all]" >&2
  exit 2
fi
blender_archive="$(realpath -e -- "$1")"
godot_archive="$(realpath -e -- "$2")"
workspace="$(realpath -m -- "$3")"
expected_commit="$4"
family="${5:-all}"
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
case "$family" in
  2012|gt|endurance|all) ;;
  *) echo "Invalid family" >&2; exit 2 ;;
esac
[[ "$expected_commit" =~ ^[0-9a-f]{40}$ ]] || { echo "Full commit SHA required" >&2; exit 2; }
[[ "$(git -C "$repo" rev-parse HEAD)" == "$expected_commit" ]] || { echo "Wrong commit" >&2; exit 1; }
[[ -z "$(git -C "$repo" status --porcelain)" ]] || { echo "Clean checkout required" >&2; exit 1; }
[[ ! -e "$3" && ! -L "$3" && ! -e "$workspace" && "$workspace" != "$repo" && "$workspace" != "$repo/"* ]] || { echo "New external workspace required" >&2; exit 1; }
for cmd in sha256sum tar unzip python3 xvfb-run; do command -v "$cmd" >/dev/null; done
verify() {
  local file="$1" expected="$2" actual
  [[ -f "$file" ]] || return 1
  actual="$(sha256sum < "$file")"
  actual="${actual%% *}"
  [[ "$actual" == "$expected" ]] || { printf 'SHA-256 mismatch for %s: %s\n' "$file" "$actual" >&2; return 1; }
  printf '%s  %s\n' "$actual" "$file"
}
blender_sha='03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc'
godot_sha='cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4'
# Check before extracting or executing either archive.
verify "$blender_archive" "$blender_sha"
verify "$godot_archive" "$godot_sha"
mkdir -- "$workspace"
mkdir -- "$workspace/runtime-blender" "$workspace/runtime-godot"
{
  printf 'commit %s\n' "$expected_commit"
  verify "$blender_archive" "$blender_sha"
  verify "$godot_archive" "$godot_sha"
} > "$workspace/runtime-receipt.txt"
tar -xJf "$blender_archive" --strip-components=1 -C "$workspace/runtime-blender"
unzip -q "$godot_archive" -d "$workspace/runtime-godot"
verify "$blender_archive" "$blender_sha"
verify "$godot_archive" "$godot_sha"
b="$workspace/runtime-blender/blender"
g="$workspace/runtime-godot/Godot_v4.7.2-stable_linux.x86_64"
"$b" --version | tee -a "$workspace/runtime-receipt.txt"
"$g" --version | tee -a "$workspace/runtime-receipt.txt"
export LIBGL_ALWAYS_SOFTWARE=1
export GITHUB_SHA="$expected_commit"
export PYTHONPATH="$repo/tools"
export PYTHONDONTWRITEBYTECODE=1
cd -- "$repo"
families=("$family")
if [[ "$family" == all ]]; then families=(2012 gt endurance); fi
failed=0
for f in "${families[@]}"; do
  if ! python3 -m asset_factory.native_atlas_qa --family "$f" --blender "$b" --godot "$g" --workspace "$workspace/native-$f" 2>&1 | tee "$workspace/native-$f.log"; then failed=1; fi
  if ! python3 -m asset_factory.compare_atlas_native --family "$f" --blender "$b" --godot "$g" --workspace "$workspace/comparison-$f" 2>&1 | tee "$workspace/comparison-$f.log"; then failed=1; fi
done
[[ "$(git rev-parse HEAD)" == "$expected_commit" && -z "$(git status --porcelain)" ]] || failed=1
printf 'native_suite_exit=%s\npromotion=BLOCKED\n' "$failed" | tee -a "$workspace/runtime-receipt.txt"
exit "$failed"
