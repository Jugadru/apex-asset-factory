"""Compare portable, editor-imported and bundled native scenes independently."""
import argparse
import json
from pathlib import Path

from asset_factory.pixel_compare import compare_pngs
from integrate import VEHICLES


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
            for route in ("repeat", "portable", "editor", "native"):
                target = folder / f"ab-{level}-{route}.png"
                case[route] = (compare_pngs(reference, target, 1280, 720)
                               if reference.is_file() and target.is_file() else {"pixel_identity":"NOT_RUN"})
            evidence[vehicle][f"LOD{level}"] = case
    (root/"equivalence.json").write_text(json.dumps(evidence, indent=2)+"\n")
    if any(item["pixel_identity"] != "PASS" or not item.get("png_sha256_equal")
           for lods in evidence.values() for case in lods.values() for item in case.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
