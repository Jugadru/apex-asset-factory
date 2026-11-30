#!/usr/bin/env bash
set -euo pipefail

out="$(realpath "$1")"
godot_bin="$(realpath "$2")"
export __GL_SYNC_TO_VBLANK=0
export LC_ALL=C
args=(--path "$out/godot" --resolution 1280x720 --script fixture.gd)

"$godot_bin" "${args[@]}" -- "$out" review > "$out/logs/godot-review.log" 2>&1
for trial in 1 2 3; do
    modes=(explicit lod0)
    if [[ $trial == 2 ]]; then modes=(lod0 explicit); fi
    for count in 1 10 20 30 40; do
        for mode in "${modes[@]}"; do
            prefix="$out/logs/$mode-$count-$trial"
            /usr/bin/time -f 'peak_rss_kib=%M' -o "$prefix.rss" \
                "$godot_bin" "${args[@]}" -- "$out" "$count" "$mode" "$trial" > "$prefix.log" 2>&1
        done
    done
done
