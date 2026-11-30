"""Native Blender gate for the .blend source and its GLB round-trip."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profiles import ASSETS


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def positive_intersection(a, b):
    """Strict separating axis test, ignoring contact at shared boundaries."""
    for triangle, other in ((a,b),(b,a)):
        for i,p in enumerate(triangle):
            q = triangle[(i+1)%3]
            nx, ny = p[1]-q[1], q[0]-p[0]
            base = nx*p[0] + ny*p[1]
            tip = nx*triangle[(i+2)%3][0] + ny*triangle[(i+2)%3][1]
            direction = 1 if tip > base else -1
            if max(direction*(nx*v[0]+ny*v[1]-base) for v in other) <= 1e-6:
                return False
    return True


def overlaps(triangles):
    bins = defaultdict(list)
    hits = 0
    for index, tri in enumerate(triangles):
        bounds = [(int(min(v[i] for v in tri)//32), int(max(v[i] for v in tri)//32)) for i in range(2)]
        buckets = [(x,y) for x in range(bounds[0][0],bounds[0][1]+1)
                         for y in range(bounds[1][0],bounds[1][1]+1)]
        candidates = set(j for bucket in buckets for j in bins[bucket])
        hits += sum(positive_intersection(tri, triangles[j]) for j in candidates)
        for bucket in buckets:
            bins[bucket].append(index)
    return hits


def topology(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    seen = set()
    components = 0
    for vertex in bm.verts:
        if vertex in seen:
            continue
        components += 1
        seen.add(vertex)
        queue = [vertex]
        while queue:
            for edge in queue.pop().link_edges:
                neighbor = next((v for v in edge.verts if v not in seen), None)
                if neighbor is not None:
                    seen.add(neighbor)
                    queue.append(neighbor)
    result = (sum(not e.is_manifold or not e.is_contiguous for e in bm.edges), components)
    bm.free()
    return result


def tire_clearance(objects, body_name, half_width, radius):
    """Sample vertical clearance at the lateral tire footprint on the native meshes."""
    indexed = {obj.name: obj for obj in objects}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body = BVHTree.FromObject(indexed[body_name], depsgraph)
    metrics = {}
    for name, obj in indexed.items():
        if not name.startswith("Wheel_"):
            continue
        tire = BVHTree.FromObject(obj, depsgraph)
        inverse = obj.matrix_world.inverted()
        down = inverse.to_3x3() @ Vector((0,0,-1))
        origin = obj.matrix_world.translation
        width = half_width[name[-1]]
        gaps = []
        hits = 0
        for i in range(-8,9):
            for j in range(-25,26):
                x, y = origin.x + width*i/8.2, origin.y + radius*j/25.5
                wheel_hit, _, _, _ = tire.ray_cast(inverse @ Vector((x,y,2)), down)
                shell_hit, _, _, _ = body.ray_cast(Vector((x,y,-.01)), Vector((0,0,1)))
                if wheel_hit is None:
                    continue
                hits += 1
                if shell_hit is not None:
                    top = (obj.matrix_world @ wheel_hit).z
                    gaps.append(shell_hit.z - top)
        metrics[name] = {"tire_samples": hits, "shell_samples": len(gaps),
                         "min_clearance_m": min(gaps) if gaps else None,
                         "penetrating_samples": sum(gap < 0 for gap in gaps)}
    return metrics


def cockpit_depth(obj):
    """Compare the surface of the opening with the two shoulders."""
    tree = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    samples = []
    for y in (.06, .31, .52):
        left, floor, right = [
            tree.ray_cast(Vector((x,y,2)), Vector((0,0,-1)))[0] for x in (-.24, 0, .24)
        ]
        if None in (left, floor, right):
            raise ValueError("Cockpit sample missed tub geometry")
        samples.append(min(left.z, right.z) - floor.z)
    return samples


def halo_mount_contacts():
    """Count mesh intersections at the three intended geometric joins."""
    from motion_audit import mesh_bvh

    ring, post, tub = (bpy.data.objects[name] for name in ("Halo_Ring", "Halo_Front_Post", "Chassis"))
    ring_tree, post_tree, tub_tree = (mesh_bvh(o.data, o.matrix_world) for o in (ring,post,tub))
    rear = ring_tree.overlap(tub_tree)
    xs = [sum(ring.data.vertices[v].co.x for v in ring.data.loop_triangles[i].vertices)/3
          for i, _ in rear]
    return {"rear_left_pairs": sum(x < 0 for x in xs), "rear_right_pairs": sum(x > 0 for x in xs),
            "post_to_ring_pairs": len(post_tree.overlap(ring_tree)),
            "post_to_tub_pairs": len(post_tree.overlap(tub_tree))}


def audit(objects, source, body_name="BodyShell", half_width=None, radius=.33015):
    metrics = Counter()
    clouds = [[],[]]
    min_altitude = math.inf
    min_uv_area = math.inf
    scales = []
    stretch = []
    atlas_area = 0.
    bounds = []
    components = {}
    pivots = {}
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        mesh.calc_tangents(uvmap=mesh.uv_layers[0].name)
        if len(mesh.uv_layers) != 2:
            raise ValueError(f"{obj.name} must have two UV sets")
        if source:
            bad_edges, count = topology(mesh)
            metrics["nonmanifold_edges"] += bad_edges
            components[obj.name] = count
        metrics["invalid_tangents"] += sum(
            not all(math.isfinite(v) for v in corner.tangent)
            or abs(corner.tangent.length - 1.) > 1e-4
            or abs(corner.normal.dot(corner.tangent)) > 1e-4
            or abs(corner.bitangent_sign) != 1.
            for corner in mesh.loops
        )
        if obj.name.startswith("Wheel_"):
            pivots[obj.name] = list(obj.matrix_world.translation)
        bounds.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        for tri in mesh.loop_triangles:
            metrics["triangles"] += 1
            metrics["zero_area_3d"] += tri.area <= 1e-10
            for channel, uv_layer in enumerate(mesh.uv_layers):
                coords = [tuple(v*2048 for v in uv_layer.data[j].uv) for j in tri.loops]
                clouds[channel].append(coords)
                area = abs(cross(*coords))/2
                uv_name = "uv0" if channel == 0 else "uv2"
                metrics[f"{uv_name}_degenerate"] += area <= 1e-6
                metrics[f"{uv_name}_out_of_bounds"] += any(
                    not 0. <= v <= 2048. for p in coords for v in p)
                if channel == 1:
                    edge = max(math.dist(coords[j], coords[(j+1)%3]) for j in range(3))
                    altitude = 2*area/edge if edge else 0.
                    metrics["uv2_subpixel"] += altitude < 1 or area < 1
                    min_altitude = min(min_altitude, altitude)
                    min_uv_area = min(min_uv_area, area)
                    if tri.area > 1e-10:
                        scales.append(math.sqrt(area / tri.area))
                        atlas_area += area
                        if area > 1e-6:
                            p, q, r = [mesh.vertices[v].co for v in tri.vertices]
                            e, f = q-p, r-p
                            horizontal = f.dot(e.normalized())
                            vertical = 2*tri.area/e.length
                            du = Vector(coords[1])-Vector(coords[0])
                            dv = Vector(coords[2])-Vector(coords[0])
                            jx = du/e.length
                            jy = (dv-jx*horizontal)/vertical
                            frobenius = jx.length_squared+jy.length_squared
                            determinant = 2*area/(e.length*vertical)
                            max_squared = (frobenius + math.sqrt(max(
                                0., frobenius**2-4*determinant**2)))/2
                            stretch.append(max_squared/determinant)
    metrics["uv0_overlap_pairs"] = overlaps(clouds[0])
    metrics["uv2_overlap_pairs"] = overlaps(clouds[1])
    def percentiles(series):
        series.sort()
        return {f"p{p}": series[int((len(series)-1)*p/100)] for p in (0, 5, 50, 95, 100)}
    ranges = [[min(v[i] for v in bounds),max(v[i] for v in bounds)] for i in range(3)]
    return {
        "metrics": dict(metrics), "bounds_blender_m": ranges, "wheel_pivots_blender_m": pivots,
        "min_uv2_altitude_px": min_altitude, "min_uv2_area_px2": min_uv_area,
        "uv2_linear_density_px_per_m": percentiles(scales),
        "uv2_stretch_ratio": percentiles(stretch),
        "uv2_area_coverage_percent": 100*atlas_area/(2048**2),
        "connected_components_by_module": components,
        "sampled_arch_clearance": tire_clearance(objects, body_name, half_width or {"F": .125, "R": .150}, radius) if source else {},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("delivery", type=Path)
    parser.add_argument("level", type=int)
    parser.add_argument("--asset", choices=ASSETS, default="gt")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    delivery, level = args.delivery.resolve(), args.level
    asset = args.asset
    bpy.ops.wm.open_mainfile(filepath=str(delivery / f"apex-{asset}-lod{level}.blend"))
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name != "Studio Floor"]
    if asset == "endurance":
        from endurance import HALF_WIDTHS, RADIUS
        source = audit(objects, True, "BodyShell", HALF_WIDTHS, RADIUS)
    elif asset != "gt":
        source = audit(objects, True, "Chassis", {"F": .0945, "R": .1143}, .3135)
        source["cockpit_depth_samples_m"] = cockpit_depth(bpy.data.objects["Chassis"])
    else:
        source = audit(objects, True)
    if asset == "monoposto-moderno":
        source["halo_mount_contacts"] = halo_mount_contacts()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(delivery / "godot/assets" / f"apex-{asset}-lod{level}.glb"))
    imported = audit([obj for obj in bpy.context.scene.objects if obj.type == "MESH"], False)
    result = {"blender": bpy.app.version_string, "source": source, "reimport": imported}
    (delivery / "reports" / f"blender-lod{level}.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")
    bad = [key for r in (source,imported) for key,value in r["metrics"].items()
           if key != "triangles" and value]
    if any(wheel["penetrating_samples"] for wheel in source["sampled_arch_clearance"].values()):
        bad.append("static arch penetration")
    if any(depth < .15 for depth in source.get("cockpit_depth_samples_m", [])):
        bad.append("cockpit recess below 0.15 m")
    if any(count == 0 for count in source.get("halo_mount_contacts", {}).values()):
        bad.append("halo mount intersection missing")
    if bad:
        raise RuntimeError(f"LOD{level} asset faults: {bad}")


if __name__ == "__main__":
    main()
