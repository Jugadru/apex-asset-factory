"""Controlled visual interventions on freshly generated PBR GLBs.

Diagnostic copies only. BIN bytes, all geometry accessors, and image payloads
remain identical to their respective parent. Never a release artifact.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import struct

from asset_factory.material_factory import glb
from asset_factory.validate_glb import MAX_BYTES, MAX_JSON, require, unique, reject_constant
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack(raw):
    require(28<=len(raw)<=MAX_BYTES,"GLB size")
    require(struct.unpack_from("<4sII",raw)==(b"glTF",2,len(raw)),"GLB header")
    n,tag=struct.unpack_from("<I4s",raw,12)
    require(tag==b"JSON" and 0<n<=MAX_JSON and n%4==0 and 28+n<=len(raw),"JSON chunk")
    doc=json.loads(raw[20:20+n],object_pairs_hook=unique,parse_constant=reject_constant)
    size,tag=struct.unpack_from("<I4s",raw,20+n)
    require(tag==b"BIN\0" and size%4==0 and 28+n+size==len(raw),"BIN chunk")
    require(len(doc["buffers"])==1 and "uri" not in doc["buffers"][0],"embedded buffer required")
    require(all("uri" not in i for i in doc["images"]),"embedded images required")
    return doc,raw[28+n:]


def variant(raw,*,remove_uv2=False,remove_normal=False):
    require(type(remove_uv2) is bool and type(remove_normal) is bool and (remove_uv2 or remove_normal),"explicit intervention required")
    doc,bin_data=unpack(raw)
    out=deepcopy(doc)
    if remove_uv2:
        for mesh in out["meshes"]:
            for prim in mesh["primitives"]:
                require("TEXCOORD_1" in prim["attributes"],"UV2 missing")
                del prim["attributes"]["TEXCOORD_1"]
    if remove_normal:
        for mat in out["materials"]:
            require("normalTexture" in mat,"normal map missing")
            del mat["normalTexture"]
    # Unreferenced accessors/textures remain in the file deliberately: no
    # repacking or rewriting of the vertex/index/image buffers.
    result=glb(out,bin_data)
    actual,payload=unpack(result)
    require(actual==out and payload==bin_data,"variant serialization drift")
    return result,{"parent_sha256":sha(raw),"sha256":sha(result),"bin_sha256":sha(payload),
                   "remove_uv2":remove_uv2,"remove_normal":remove_normal,
                   "geometry_buffer_unchanged":True,"promotion":"BLOCKED"}


def capture_variant(staging,expected_sha,root,godot,**options):
    src=Path(staging)
    raw=(src/"asset.glb").read_bytes()
    require(sha(raw)==expected_sha,"visual parent hash mismatch")
    root.mkdir()
    staged=root/"staging";staged.mkdir()
    output,receipt=variant(raw,**options)
    (staged/"asset.glb").write_bytes(output)
    for name in ("project.godot","staging.gd"):
        shutil.copyfile(src/name,staged/name)
    first=root/"first";second=root/"repeat"
    capture_full_detail(staged,first,godot,receipt["sha256"])
    capture_full_detail(staged,second,godot,receipt["sha256"])
    aa=compare_pngs(first/"capture.png",second/"capture.png",960,540)
    require(aa["pixel_identity"]=="PASS" and aa["png_sha256_equal"],"diagnostic A/A unstable")
    require(sha((src/"asset.glb").read_bytes())==expected_sha,"visual parent changed")
    receipt["aa"]=aa
    return first/"capture.png",receipt


def isolate(reference,candidate,ref_sha,cand_sha,ref_capture,cand_capture,workspace,godot):
    """2 x 3 controlled matrix: original, split-only, split+UV2; normal on/off."""
    root=Path(workspace);root.mkdir()
    images={"reference_on":Path(ref_capture),"atlas_on":Path(cand_capture)}
    reports={}
    for label,src,digest,options in (
        ("split_on",candidate,cand_sha,{"remove_uv2":True}),
        ("reference_off",reference,ref_sha,{"remove_normal":True}),
        ("split_off",candidate,cand_sha,{"remove_uv2":True,"remove_normal":True}),
        ("atlas_off",candidate,cand_sha,{"remove_normal":True}),
    ):
        images[label],reports[label]=capture_variant(src,digest,root/label,godot,**options)
    differences={}
    for a,b in (("reference_on","split_on"),("split_on","atlas_on"),
                ("reference_off","split_off"),("split_off","atlas_off"),
                ("reference_on","atlas_on"),("reference_off","atlas_off")):
        differences[a+"__"+b]=compare_pngs(images[a],images[b],960,540)
    return {"status":"DIAGNOSTIC_COMPLETE","variants":reports,"comparisons":differences,
            "scope":"software Godot; normal texture binding intervention also may change importer tangent behavior",
            "promotion":"BLOCKED"}
