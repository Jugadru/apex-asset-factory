"""Encode the verified native draw order in an explicit-LOD atlas GLB."""
import json
import struct

from asset_factory.authored_mesh_contract import rows, unpack
from asset_factory.build import HERE
from asset_factory.legacy_authored_chain import strict_log
from asset_factory.material_factory import glb
from asset_factory.secure_run import run
from asset_factory.validate_glb import MAX_BYTES, require


def oriented_key(corners):
    return min(corners, corners[1:] + corners[:1], corners[2:] + corners[:2])


def ordered_rows(indices, keys, reference):
    require(len(indices) == len(reference) and len(indices) % 3 == 0, "draw-order coverage")
    faces = {}
    for start in range(0, len(indices), 3):
        ids = indices[start:start + 3]
        corners = tuple(keys[i] for i in ids)
        key = oriented_key(corners)
        require(len(set(corners)) == 3 and key not in faces, "ambiguous atlas face")
        faces[key] = dict(zip(corners, ids))
    order = []
    for start in range(0, len(reference), 3):
        # Godot reverses the last two indices when reading an indexed glTF.
        corners = tuple(tuple(reference[start + k]) for k in (0, 2, 1))
        face = faces.pop(oriented_key(corners), None)
        require(face is not None, "historical face missing or reversed")
        order.extend(face[p] for p in corners)
    require(not faces, "unmatched atlas faces")
    return order


def replace_rows(doc, payload, accessor, values, fmt):
    acc = doc["accessors"][accessor]
    payload.extend(bytes((-len(payload)) % 4))
    offset = len(payload)
    for value in values:
        payload.extend(fmt.pack(*value))
    view = dict(doc["bufferViews"][acc["bufferView"]])
    view.update(byteOffset=offset, byteLength=len(payload) - offset)
    view.pop("byteStride", None)
    acc.update(bufferView=len(doc["bufferViews"]), count=len(values))
    doc["bufferViews"].append(view)
    acc.pop("byteOffset", None)
    for field, bound in (("min", min), ("max", max)):
        if field in acc:
            acc[field] = list(map(bound, zip(*values)))


def encode(raw, reference, *, isolate_faces=True):
    doc, original = unpack(raw)
    payload = bytearray(original)
    nodes = [node for node in doc["nodes"] if "mesh" in node]
    require({n["name"] for n in nodes} == set(reference) and
            len({n["mesh"] for n in nodes}) == len(nodes) == len(reference), "mesh coverage")
    for node in nodes:
        mesh = doc["meshes"][node["mesh"]]
        for prim, faces in zip(mesh["primitives"], reference[node["name"]], strict=True):
            attrs = prim["attributes"]
            require(set(attrs) in ({"POSITION","NORMAL","TANGENT","TEXCOORD_0"},
                                   {"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"}),
                    "unsupported atlas attributes")
            arrays = {key: rows(doc, original, idx, int(doc["accessors"][idx]["type"][-1]))
                      for key, idx in attrs.items()}
            keys = [p + uv for p, uv in zip(arrays["POSITION"], arrays["TEXCOORD_0"], strict=True)]
            index = prim["indices"]
            ids = [row[0] for row in rows(doc, original, index, 1)]
            order = ordered_rows(ids, keys, faces)
            # Distinct index rows keep the cache optimizer from moving another
            # face ahead of this one. Every attribute is copied from its corner.
            if isolate_faces:
                for key, idx in attrs.items():
                    values = [arrays[key][i] for i in order]
                    replace_rows(doc, payload, idx, values, struct.Struct("<" + "f" * len(values[0])))
                order = list(range(len(order)))
            small = max(order) < 65536
            doc["accessors"][index]["componentType"] = 5123 if small else 5125
            replace_rows(doc, payload, index, [(i,) for i in order],
                         struct.Struct("<H" if small else "<I"))
    doc["buffers"][0]["byteLength"] = len(payload)
    data = glb(doc, payload)
    require(len(data) <= MAX_BYTES, "ordered atlas exceeds GLB budget")
    return data


def write_draw_order(godot, historical, source, output, work, *, isolate_faces=True):
    receipt = work / "draw-order.json"
    strict_log(run([godot, "--headless", "--path", str(historical), "--script",
                    str(HERE / "atlas_draw_order.gd"), "--", str(receipt)], work,
                   work / "draw-order.log", 120))
    with output.open("xb") as stream:
        stream.write(encode(source.read_bytes(), json.loads(receipt.read_text()), isolate_faces=isolate_faces))
