"""Causal diagnostic controls for the UV2/LOD regression.

The constant UV2 mesh is intentionally invalid as a baking atlas. It is never
a candidate or a replacement for the original native gates.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from asset_factory.atlas_capture import capture_full_detail
from asset_factory.material_factory import glb, generate
from asset_factory.native_atlas_qa import audit_lod_uv
from asset_factory.pixel_compare import compare_pngs
from asset_factory.validate_glb import inspect, read_document, require, MAX_BYTES

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def neutralize_uv2(source, output, expected_sha, budget):
    """Preserve every byte outside dedicated UV2 rows, including index buffers."""
    source, output = Path(source), Path(output)
    require(not output.exists() and not output.is_symlink(), "new control path required")
    before, doc, decoded = inspect(source, budget, allow_uv2=True)
    parsed, data, sha, _ = read_document(source)
    require(before["sha256"] == sha == expected_sha and parsed == doc, "control source identity")
    uv2 = set()
    other = set()
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            uv2.add(prim["attributes"]["TEXCOORD_1"])
            other.update(v for k,v in prim["attributes"].items() if k != "TEXCOORD_1")
            other.add(prim["indices"])
    require(not uv2 & other, "aliased UV2 accessor")
    payload = bytearray(data)
    ranges = []
    for idx in sorted(uv2):
        acc = doc["accessors"][idx]
        view = doc["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0)
        length = view["byteLength"]
        require(acc["componentType"] == 5126 and acc["type"] == "VEC2"
                and acc.get("byteOffset", 0) == 0 and view.get("byteStride", 8) == 8
                and length == acc["count"] * 8, "expected dedicated tightly packed UV2")
        for j, v in enumerate(doc["bufferViews"]):
            if j == acc["bufferView"]:
                continue
            a = v.get("byteOffset", 0)
            require(start+length <= a or a+v["byteLength"] <= start, "aliased UV2 bytes")
        require(all(doc["accessors"][j]["bufferView"] != acc["bufferView"] for j in other), "shared UV2 view")
        ranges.append((start, length))
        payload[start:start+length] = bytes(length)
    raw = glb(doc, payload)
    require(len(raw) <= MAX_BYTES, "control size")
    with output.open("xb") as f:
        f.write(raw)
    after, out_doc, out_dec = inspect(output, budget, allow_uv2=True)
    require(out_doc == doc and after["triangles"] == before["triangles"], "control metadata drift")
    require(all(decoded[j] == out_dec[j] for j in other), "control geometry changed")
    require(all(all(tuple(row) == (0.,0.) for row in out_dec[j]) for j in uv2), "control UV2 not neutral")
    require(digest(source) == expected_sha, "source changed")
    return {"sha256": after["sha256"], "source_sha256": expected_sha,
            "triangles": before["triangles"], "uv2_bytes_zeroed": sum(n for _,n in ranges),
            "scope": "INTENTIONALLY_INVALID_UV2_DIAGNOSTIC", "promotion": "BLOCKED"}


def corner_audit(godot, staging):
    script = "corner_tangent_audit.gd"
    shutil.copyfile(HERE/script, staging/script)
    result = subprocess.run([godot,"--headless","--path",str(staging),"--script","res://"+script],
                            capture_output=True,text=True,check=True,timeout=60)
    require("ERROR:" not in result.stderr and "ERROR:" not in result.stdout, "native corner audit error")
    reports = [json.loads(line.removeprefix("CORNER_AUDIT ")) for line in result.stdout.splitlines()
               if line.startswith("CORNER_AUDIT ")]
    require(len(reports)==1, "expected one corner audit")
    return reports[0]


def diagnose(root, godot, size, reference_report, adaptive_report):
    """Same import profile, source and maps; manipulate only UV2 coordinates."""
    root = Path(root)
    reference = root/"reference"
    adaptive = root/"adaptive"
    report = {"scope":"CAUSAL_DIAGNOSTIC_ONLY","promotion":"BLOCKED",
              "status":"INCONCLUSIVE"}
    w = root/"seam-diagnostic"
    w.mkdir()
    # Keep the old default and full-detail strict gates unchanged.
    try:
        baseline = root/"reference-full"
        candidate = root/"adaptive-full"
        report["reference_corners"] = corner_audit(godot, baseline)
        report["adaptive_corners"] = corner_audit(godot, candidate)
        report["reference_precise_lods"] = audit_lod_uv(godot, baseline)
        report["adaptive_precise_lods"] = audit_lod_uv(godot, candidate)
        precise_default = w/"reference-precise-default"
        capture_full_detail(reference/"staging", precise_default, godot,
                            reference_report["asset"]["sha256"], full_detail=False)
        report["compression_only_ab"] = compare_pngs(reference/"staging/capture.png",
                                                      precise_default/"capture.png",960,540)
        report["matched_default_ab"] = compare_pngs(precise_default/"capture.png",
                                                   adaptive/"staging/capture.png",960,540)
        # Original indexed rows retained; UV2 has zero area by design, never usable.
        atlas = adaptive/"atlas.glb"
        neutral = w/"neutral.glb"
        budget = adaptive_report["asset"]["triangles"]
        report["neutral_control"] = neutralize_uv2(atlas,neutral,adaptive_report["uv_atlas"]["sha256"],budget)
        staging = w/"staging"
        staging.mkdir()
        for name in ("project.godot","staging.gd"):
            shutil.copyfile(adaptive/"staging"/name,staging/name)
        material = generate(neutral,report["neutral_control"]["sha256"],
                            staging/"asset.glb",budget,size,True,uv_atlas=True)
        require(material["maps"] == reference_report["asset"]["maps"], "control map drift")
        dest = w/"neutral-full"
        capture_full_detail(staging,dest,godot,material["sha256"])
        report["neutral_lods"] = audit_lod_uv(godot,dest)
        report["neutral_corners"] = corner_audit(godot,dest)
        report["neutral_full_ab"] = compare_pngs(baseline/"capture.png",dest/"capture.png",960,540)
        report["status"] = "MEASURED"
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        report["error"] = str(exc)[:1000]
    return report
