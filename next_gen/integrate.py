"""Stage byte-identical authored vehicle packages with a strict portable GLB gate."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil

from asset_factory.authored_mesh_contract import validate_policy, geometry, rows, unpack

from fleet import VEHICLES


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stage(source, destination, vehicle):
    expected = json.loads(Path(__file__).with_name("integration-lock.json").read_text())[vehicle]
    manifest = source / "MANIFESTO.json"
    if digest(manifest) != expected:
        raise ValueError("Unexpected release manifest")
    records = {item["path"]: item["sha256"] for item in json.loads(manifest.read_text())["artifacts"]}
    if vehicle == "endurance":
        pinned = json.loads(Path(__file__).with_name("endurance-e04-inputs.json").read_text())["files"]
        if pinned["MANIFESTO.json"] != expected:
            raise ValueError("E04 manifest lock mismatch")
        for name, checksum in pinned.items():
            if name == "MANIFESTO.json":
                continue
            if records.get(name) != checksum or digest(source / name) != checksum:
                raise ValueError(f"E04 approved input mismatch: {name}")
    for name, checksum in records.items():
        if digest(source / name) != checksum:
            raise ValueError(f"Asset checksum mismatch: {name}")
    validate_policy([18, 30, 45], 2)
    entries, wheel_pivots = [], None
    for level in range(4):
        stem = f"apex-{vehicle}-lod{level}"
        name = f"godot/assets/{stem}.glb"
        doc, buffer = unpack((source / name).read_bytes())
        count = 0
        for mesh in doc["meshes"]:
            for primitive in mesh["primitives"]:
                keys, indices = geometry(doc, buffer, primitive)
                attrs = primitive["attributes"]
                uv2 = rows(doc, buffer, attrs["TEXCOORD_1"], 2)
                tangent = rows(doc, buffer, attrs["TANGENT"], 4)
                if len(keys) != len(uv2) or len(keys) != len(tangent):
                    raise ValueError("Vertex attribute counts diverge")
                for key, (x,y,z,w) in zip(keys, tangent):
                    if (not all(map(math.isfinite, (x,y,z,w))) or abs(x*x+y*y+z*z-1) > .001
                            or abs(x*key[3]+y*key[4]+z*key[5]) > .001 or abs(w) != 1):
                        raise ValueError("Invalid serialized tangent")
                count += len(indices)//3
        pivots = {n["name"]: [n.get(k) for k in ("translation", "rotation", "scale")]
                  for n in doc["nodes"] if n.get("name","").startswith("Wheel_")}
        if len(pivots) != 4 or (wheel_pivots is not None and wheel_pivots != pivots):
            raise ValueError("Wheel pivot mismatch")
        wheel_pivots = pivots
        if entries and count >= entries[-1]["triangles"]:
            raise ValueError("Triangle counts must strictly decrease")
        entries.append({"level": level, "path": name, "sha256": records[name], "triangles": count})
    if len({item["sha256"] for item in entries}) != 4:
        raise ValueError("Duplicate GLBs")
    destination.mkdir()
    for subdir in ("reports", "logs", "captures", "godot/assets"):
        (destination/subdir).mkdir(parents=True, exist_ok=True)
    for name in records:
        (destination/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/name, destination/name)
        if digest(destination/name) != records[name]:
            raise OSError(f"Stage copy mismatch: {name}")
    fixture = Path(__file__).parent/"godot"
    for filename in ("project.godot","fixture.gd","gt_vehicle.gd","equivalence.gd",
                     "preserve_authored_mesh.gd",
                     f"legacy-{vehicle}-contract.json"):
        shutil.copyfile(fixture/filename, destination/"godot"/filename)
    shutil.copyfile(Path(__file__).parents[1]/"tools/asset_factory/explicit_lod_controller.gd",
                    destination/"godot/explicit_lod_controller.gd")
    for item in entries:
        shutil.copyfile(fixture/"import-profile.txt", destination/(item["path"]+".import"))
    shutil.copyfile(destination/"textures/livery-ember.png", destination/"godot/assets/livery-ember.png")
    (destination/"reports/bridge.json").write_text(json.dumps({"vehicle":vehicle,
        "source_manifest_sha256":expected,"portable":"BYTE_IDENTICAL","levels":entries}, indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("vehicle", choices=VEHICLES)
    args = parser.parse_args()
    stage(args.packages/VEHICLES[args.vehicle], args.output, args.vehicle)


if __name__ == "__main__":
    main()
