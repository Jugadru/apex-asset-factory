"""Diagnostic-only UV0 byte crossover on isolated legacy source copies."""
import math
import struct
from pathlib import Path
import shutil
from asset_factory.validate_glb import inspect, read_document, require
from asset_factory.build import digest, read_request
from asset_factory.uv_repair import repair
from asset_factory.material_factory import generate
from asset_factory.secure_run import run
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs


def crossover(doc, candidate, reference):
    """Permit only isolated tightly packed float32 UV0 views; reject all other drift."""
    require(len(candidate)==len(reference),"buffer length mismatch")
    uv=set()
    other=set()
    for mesh in doc["meshes"]:
        for p in mesh["primitives"]:
            uv.add(p["attributes"]["TEXCOORD_0"])
            other.update(i for k,i in p["attributes"].items() if k!="TEXCOORD_0")
            other.add(p["indices"])
    require(uv and not uv & other,"aliased UV accessor")
    accessors=doc["accessors"]
    views=doc["bufferViews"]
    result=bytearray(candidate)
    spans=[]
    changed=0
    for i in sorted(uv):
        acc=accessors[i]
        vi=acc["bufferView"]
        v=views[vi]
        n=acc["count"]
        require(acc["componentType"]==5126 and acc["type"]=="VEC2"
                and not acc.get("normalized",False) and "sparse" not in acc
                and acc.get("byteOffset",0)==0 and v.get("byteStride",8)==8
                and v["buffer"]==0 and v["byteLength"]==n*8,"unsupported UV layout")
        start=v.get("byteOffset",0)
        end=start+n*8
        require(n>0 and 0<=start<end<=len(candidate),"UV bounds")
        require(not any(a["bufferView"]==vi for j,a in enumerate(accessors) if j!=i),
                "shared UV view")
        for j,w in enumerate(views):
            if j!=vi:
                a=w.get("byteOffset",0)
                b=a+w["byteLength"]
                require(end<=a or b<=start,"overlapping UV view")
        for off in range(start,end,8):
            x=struct.unpack_from("<2f",candidate,off)
            y=struct.unpack_from("<2f",reference,off)
            require(all(map(math.isfinite,x+y)),"nonfinite UV")
            changed+=int(candidate[off:off+8]!=reference[off:off+8])
        result[start:end]=reference[start:end]
        spans.append([start,end])
    require(result==reference,"non-UV byte drift")
    return bytes(result),{"changed_uv_rows":changed,"uv_spans":len(spans),"non_uv_bytes":"EXACT"}


def swap_files(candidate, reference, output, budget):
    _,a,_=inspect(candidate,budget)
    _,b,_=inspect(reference,budget)
    require(a==b,"source document mismatch")
    _,x,_,_=read_document(candidate)
    _,y,_,_=read_document(reference)
    result,receipt=crossover(a,bytes(x),bytes(y))
    raw=candidate.read_bytes()
    offset=28+struct.unpack_from("<I",raw,12)[0]
    with output.open("xb") as f:
        f.write(raw[:offset]+result+raw[offset+len(result):])
    _,c,_=inspect(output,budget)
    require(c==a,"output document drift")
    receipt.update(candidate_sha256=digest(candidate),reference_sha256=digest(reference),
                   output_sha256=digest(output),output_equals_reference=digest(output)==digest(reference))
    return receipt


def render(args, root, source, budget, size, template):
    root.mkdir()
    repaired=root/"repaired.glb"
    repair(source,repaired,digest(source),budget)
    stage=root/"stage"
    stage.mkdir()
    asset=stage/"asset.glb"
    receipt=generate(repaired,digest(repaired),asset,budget,size,True)
    require(receipt["uv_degenerate_triangles"]==0,"repaired base UV regression")
    for name in ("project.godot","staging.gd"):
        shutil.copyfile(template/name,stage/name)
    log=run([args.godot,"--headless","--editor","--import","--path",str(stage)],root,root/"import.log",120)
    require("ERROR:" not in log,"crossover import error")
    prefix=["xvfb-run","-a"] if shutil.which("xvfb-run") else []
    log=run(prefix+[args.godot,"--path",str(stage),"--rendering-method","gl_compatibility","--audio-driver","Dummy",
        "--script","res://staging.gd","--","--capture"],root,root/"capture.log",60)
    require("ERROR:" not in log and "APEX_IMPORT " in log,"crossover capture error")
    capture_full_detail(stage,root/"full",args.godot,digest(asset))
    return {"pbr_sha256":digest(asset),"default":stage/"capture.png","full":root/"full/capture.png"}


def diagnose_crossover(args, root, size):
    w=root/"uv0-crossover"
    w.mkdir()
    ref=root/"reference/source/staging/asset.glb"
    cand=root/"candidate/source/staging/asset.glb"
    initial=(digest(ref),digest(cand))
    budget=read_request(root/"candidate/source/request.json")["triangle_budget"]
    swapped=w/"swapped.glb"
    receipt=swap_files(cand,ref,swapped,budget)
    template=root/"candidate/pbr/staging"
    # Same candidate PBR pipeline and camera for both sides; never forge source receipts.
    control=render(args,w/"control",cand,budget,size,template)
    cross=render(args,w/"cross",swapped,budget,size,template)
    comparisons={}
    for mode,path in (("default","pbr/staging/capture.png"),("full","full/capture.png")):
        comparisons[mode]={
            "control_vs_candidate":compare_pngs(control[mode],root/"candidate"/path,960,540),
            "cross_vs_reference":compare_pngs(cross[mode],root/"reference"/path,960,540),
            "control_vs_cross":compare_pngs(control[mode],cross[mode],960,540)}
    require(initial==(digest(ref),digest(cand)),"original source changed")
    return {"status":"MEASURED","promotion":"BLOCKED","swap":receipt,"comparisons":comparisons,
            "control_pbr_sha256":control["pbr_sha256"],"cross_pbr_sha256":cross["pbr_sha256"]}
