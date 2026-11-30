"""Summarize native results and retain individual benchmark trials."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare_images(on, off):
    with Image.open(on) as ao, Image.open(off) as reference:
        diff = ImageChops.difference(ao.convert("RGB"), reference.convert("RGB"))
        maximum = ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]), diff.split()[2])
        histogram = maximum.histogram()
        return {
            "size": list(ao.size), "pixels_changed": sum(histogram[1:]),
            "pixels_changed_over_8_of_255": sum(histogram[9:]),
            "mean_max_channel_difference_0_to_255": (
                sum(value*count for value, count in enumerate(histogram)) / sum(histogram)
            ),
        }


def summarize(directory):
    reports = directory / "reports"
    native = read_json(reports / "godot-native.json")
    if native["status"] != "PASS":
        raise ValueError(f"Godot native gate failed: {native['problems']}")
    movement = read_json(reports / "blender-wheel-motion.json")
    poses = [pose for level in movement.values() for pose in level]
    contact = sum(pose["intersecting_triangle_pairs"] > 0 for pose in poses)
    if len(poses) != 192 or contact:
        raise ValueError(f"Visual wheel motion: {len(poses)} poses and {contact} contacts")
    asset_id = native.get("asset", "gt")
    assets = []
    for level, mesh in enumerate(native["geometry"]):
        blender = read_json(reports / f"blender-lod{level}.json")
        for side in ("source", "reimport"):
            metrics = blender[side]["metrics"]
            if metrics["triangles"] != mesh["triangles"]:
                raise ValueError(f"LOD{level} triangle count diverges between runtimes")
            if any(count for name, count in metrics.items() if name != "triangles"):
                raise ValueError(f"LOD{level} Blender {side} gate failed")
        source = blender["source"]
        minimum_clearance = min((m["min_clearance_m"] for m in source["sampled_arch_clearance"].values()
                                 if m["min_clearance_m"] is not None), default=None)
        assets.append({
            "level": level, "triangles": mesh["triangles"], "surfaces": mesh["surfaces"],
            "godot_packed_mesh_bytes": mesh["packed_mesh_bytes"],
            "minimum_sampled_static_arch_clearance_mm": 1000*minimum_clearance if minimum_clearance is not None else None,
            "minimum_uv2_altitude_px_blender": source["min_uv2_altitude_px"],
            "minimum_uv2_area_px2_blender": source["min_uv2_area_px2"],
            "minimum_uv2_altitude_px_godot": mesh["min_uv2_altitude_px"],
            "minimum_uv2_area_px2_godot": mesh["min_uv2_area_px2"],
            "uv2_area_coverage_percent": source["uv2_area_coverage_percent"],
            "uv2_stretch_p95": source["uv2_stretch_ratio"]["p95"],
            "uv2_stretch_max": source["uv2_stretch_ratio"]["p100"],
            "uv2_texel_density_p5_p95": [source["uv2_linear_density_px_per_m"][p] for p in ("p5", "p95")],
            "glb_bytes": (directory / "godot" / "assets" / f"apex-{asset_id}-lod{level}.glb").stat().st_size,
        })
    rows = []
    adapter = None
    for count in (1, 10, 20, 30, 40):
        for mode in ("explicit", "lod0"):
            trials = [read_json(reports / f"{mode}-{count}-{trial}.json") for trial in (1,2,3)]
            for trial in trials:
                if (trial["vehicles"], trial["mode"], trial["resolution"], trial["vsync"]) != (
                    count, mode, [1280,720], 0
                ):
                    raise ValueError("Benchmark did not follow the configured protocol")
                adapter = trial["adapter"] if adapter is None else adapter
                if trial["adapter"] != adapter or len(trial["frame_ms"]) != 150:
                    raise ValueError("Benchmark adapter or sample count changed")
                if sum(trial["levels"]) != count or trial["levels"] != trials[0]["levels"]:
                    raise ValueError("Benchmark LOD populations differ")
            rss = [int((directory / "logs" / f"{mode}-{count}-{i}.rss").read_text().split("=")[1])
                   for i in (1,2,3)]
            rows.append({
                "vehicles": count, "mode": mode, "lod_population": trials[0]["levels"],
                "frame_p50_ms": median(t["p50_ms"] for t in trials),
                "frame_p95_ms": median(t["p95_ms"] for t in trials),
                "per_trial_p50_ms": [t["p50_ms"] for t in trials],
                "per_trial_p95_ms": [t["p95_ms"] for t in trials],
                "draw_calls_typical": Counter(v for t in trials for v in t["draw_calls"]).most_common(1)[0][0],
                "primitives_typical": Counter(v for t in trials for v in t["primitives"]).most_common(1)[0][0],
                "renderer_buffer_bytes_median": median(t["reported_buffer_bytes"] for t in trials),
                "renderer_texture_bytes_median": median(t["reported_texture_bytes"] for t in trials),
                "peak_rss_kib_median": median(rss),
            })
    output = {
        "asset": asset_id, "assets": assets, "wheel_motion_poses": len(poses), "adapter": adapter, "benchmark": rows,
        "ao_on_off": compare_images(directory / "captures/godot-ember.png",
                                    directory / "captures/godot-ember-ao-off.png"),
    }
    (reports / "summary.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    with (reports / "benchmark-summary.csv").open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("delivery", type=Path)
    summarize(parser.parse_args().delivery)


if __name__ == "__main__":
    main()
