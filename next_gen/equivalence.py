"""Compare portable, editor-imported and bundled native scenes independently."""
import argparse
import json
from pathlib import Path

from asset_factory.pixel_compare import compare_pngs
from apex_lab_graphics import inspect as inspect_png
from integrate import VEHICLES


def compare(left, right):
    if not left.is_file() or not right.is_file():
        return {"pixel_identity": "NOT_RUN"}
    a = inspect_png(left, 1280, 720)
    b = inspect_png(right, 1280, 720)
    if a["sha256"] == b["sha256"]:
        return {"pixel_identity":"PASS", "png_sha256_equal":True, "changed_pixels":0,
                "max_channel_delta":0, "png_sha256":a["sha256"]}
    return compare_pngs(left, right, 1280, 720)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    root = parser.parse_args().results.resolve()
    evidence = {}
    for vehicle in VEHICLES:
        folder = root / vehicle / "captures"
        evidence[vehicle] = {}
        for level in range(4):
            case = {}
            reference = folder / f"ab-{level}-reference.png"
            def file(route):
                return folder / f"ab-{level}-{route}.png"
            for route in ("repeat", "portable", "editor", "native", "ordered-first", "portable-scene"):
                case[route] = compare(reference, file(route))
            case["portable_scene_repeat"] = compare(file("portable-scene"), file("portable-scene-repeat"))
            case["native_vs_editor"] = compare(file("editor"), file("native"))
            case["ordered_repeat"] = compare(file("ordered-first"), file("ordered-repeat"))
            evidence[vehicle][f"LOD{level}"] = case
    (root/"equivalence.json").write_text(json.dumps(evidence, indent=2)+"\n")
    required_routes = ("repeat", "portable", "editor", "native",
                       "portable-scene", "portable_scene_repeat")
    if any(item["pixel_identity"] != "PASS" or not item.get("png_sha256_equal")
           for lods in evidence.values() for case in lods.values()
           for item in (case[route] for route in required_routes)):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
