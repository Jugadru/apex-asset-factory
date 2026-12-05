"""Preserve valid parts of Blender's connected unwrap when cutting defective faces."""
from collections import defaultdict

from asset_factory.connected_uv2_audit import RES, audit, cross, labels_for, require
from asset_factory.connected_uv2_repack import FLOOR, altitude, pack_entries


def refine_plan(parts, plans):
    require(len(parts) == len(plans), "incomplete native unwrap")
    entries = []
    offset = 0
    detached = 0
    kept = 0
    for part, corners in zip(parts, plans):
        ids = part["indices"]
        groups = defaultdict(list)
        for face, label in enumerate(labels_for([part], [corners])):
            groups[label].append(face)
        triangles = [corners[i:i + 3] for i in range(0, len(corners), 3)]
        pixels = [[(u * RES, v * RES) for u, v in tri] for tri in triangles]

        rejected = {i for i, tri in enumerate(pixels) if altitude(tri) < FLOOR}
        for faces in groups.values():
            overlapping = set()
            audit([triangles[i] for i in faces], [0] * len(faces), overlapping_faces=overlapping)
            rejected.update(faces[i] for i in overlapping)

        # A removed face can disconnect its former island. Each remaining
        # component needs its own rectangle and its own four-pixel clearance.
        surviving = [i for i in range(len(triangles)) if i not in rejected]
        surviving_ids = [i for face in surviving for i in ids[3 * face:3 * face + 3]]
        surviving_uvs = [uv for face in surviving for uv in triangles[face]]
        components = defaultdict(list)
        labels = labels_for([dict(positions=part["positions"], indices=surviving_ids)], [surviving_uvs])
        for face, label in zip(surviving, labels):
            components[label].append(face)
        for faces in components.values():
            entries.append(([offset + i for i in faces], [pixels[i] for i in faces]))

        for face in sorted(rejected):
            height = 4.0 if cross(*pixels[face]) >= 0 else -4.0
            entries.append(([offset + face], [[(0., 0.), (4., 0.), (0., height)]]))
        detached += len(rejected)
        kept += len(surviving)
        offset += len(triangles)
    return pack_entries(parts, entries, {"native_triangles_retained": kept,
                        "triangles_reparameterized": detached, "output_charts": len(entries)})
