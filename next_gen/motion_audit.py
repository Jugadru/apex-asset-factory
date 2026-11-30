"""Check sampled tire-to-shell intersections in the Blender source."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profiles import ASSETS


def mesh_bvh(mesh, matrix):
    mesh.calc_loop_triangles()
    return BVHTree.FromPolygons(
        [matrix @ v.co for v in mesh.vertices],
        [tuple(tri.vertices) for tri in mesh.loop_triangles],
        all_triangles=True,
    )


def check(path, asset):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    if asset not in {"gt", "endurance"}:
        names = ("Chassis", "Sidepod_L", "Sidepod_R", "Floor", "FrontWing", "Front_flap_L",
                 "Front_flap_R", "Front_endplate_L", "Front_endplate_R")
        if asset == "monoposto-moderno":
            names += ("Floor_Fence_L", "Floor_Fence_R", "Cascade_L", "Cascade_R")
    else:
        names = ("BodyShell",)
    obstacles = [mesh_bvh(obj.data, obj.matrix_world) for name in names
                 if (obj := bpy.data.objects.get(name)) and obj.type == "MESH"]
    entries = []
    for tire in (v for v in bpy.context.scene.objects if v.name.startswith("Wheel_")):
        rest = tire.matrix_world.copy()
        pivot = rest.translation.copy()
        steering = (-.27, 0, .27) if tire.name.endswith("_F") else (0,)
        for steer in steering:
            for travel in (-.02, 0, .02):
                for spin in (0, .4):
                    basis = (Matrix.Rotation(steer, 4, "Z") @ rest.to_3x3().to_4x4()
                             @ Matrix.Rotation(spin, 4, "Z"))
                    basis.translation = pivot + Vector((0,0,travel))
                    tire_tree = mesh_bvh(tire.data, basis)
                    entries.append({
                        "part": tire.name, "steering_rad": steer, "travel_m": travel,
                        "spin_rad": spin, "intersecting_triangle_pairs": sum(len(body.overlap(tire_tree)) for body in obstacles),
                    })
    return entries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("delivery", type=Path)
    parser.add_argument("levels", type=int, nargs="*", default=list(range(4)))
    parser.add_argument("--asset", choices=ASSETS, default="gt")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    modes = {}
    for level in args.levels:
        modes[str(level)] = check(args.delivery / f"apex-{args.asset}-lod{level}.blend", args.asset)
    path = args.delivery / "reports" / "blender-wheel-motion.json"
    path.write_text(json.dumps(modes, indent=2) + "\n", encoding="utf-8")
    bad = sum(bool(case["intersecting_triangle_pairs"]) for cases in modes.values() for case in cases)
    if bad:
        raise RuntimeError(f"Found shell contact in {bad} visual wheel poses")


if __name__ == "__main__":
    main()
