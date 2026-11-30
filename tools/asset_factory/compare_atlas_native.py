"""Compare reference, independent atlas and experimental paired atlas in isolation.

No promotion. Failed candidates are retained and do not suppress the other
architecture. The existing independent-only CI remains unchanged.
"""
import argparse
import json
import os
from pathlib import Path
from asset_factory.build import build, HERE, ROOT, digest
from asset_factory.stage_pbr import stage
from asset_factory.native_atlas_qa import CASES, LOD_COUNTS, audit_lod_uv, logs
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs
from asset_factory.validate_glb import require
from asset_factory.seam_diagnostic import diagnose


def exact_image(a,b):
    r=compare_pngs(a,b,960,540)
    return r,r["pixel_identity"]=="PASS" and r["png_sha256_equal"]


def candidate(src, source_sha, baseline, baseline_full, baseline_report,
              args, root, lod, size, triangles, layout):
    dst=root/layout
    report={"status":"FAIL","layout":layout,"visual_review":"NOT_RUN",
            "promotion":"BLOCKED","violations":[]}
    bad=report["violations"]
    try:
        kwargs={"atlas_layout":layout} if layout in ("paired","adaptive") else {}
        r=stage(src,source_sha,args.blender,args.godot,dst,size,True,True,True,True,2048,**kwargs)
        report["stage"]=r
        require(r["status"]=="PASS","native stage failed: "+str(r.get("error","unknown")))
        require(r["asset"]["triangles"]==triangles,"historical triangle count drift")
        lods=audit_lod_uv(args.godot,dst/"staging")
        report["lod_uv0"]=lods
        expected=LOD_COUNTS[args.family][lod]
        if lods["lod_levels"]!=expected:bad.append(f"expected {expected} LODs, got {lods['lod_levels']}")
        if lods["base_uv0_degenerate"] or lods["lod_uv0_degenerate"]:bad.append("Godot UV0 degenerate triangles")
        for engine in ("blender","godot"):
            uv=r[engine+"_uv_precision"]
            if uv["subpixel_altitude_triangles"]:bad.append(engine+" UV2 subpixel")
            if uv["uv2_overlap"]!="PASS":bad.append(engine+" UV2 overlap")
        if r["asset"]["maps"]!=baseline_report["asset"]["maps"]:bad.append("PBR map regression")
        report["default_ab"],ok=exact_image(baseline/"staging/capture.png",dst/"staging/capture.png")
        if not ok:bad.append("default A/B mismatch")
        full=root/(layout+"-full")
        report["full_capture"]=capture_full_detail(dst/"staging",full,args.godot,r["asset"]["sha256"])
        report["full_ab"],ok=exact_image(baseline_full/"capture.png",full/"capture.png")
        if not ok:bad.append("full detail A/B mismatch")
        atlas=r["uv_atlas"]
        report["metrics"]={
            "occupied_uv_fraction":atlas["paired"]["occupied_uv_fraction"] if layout in ("paired","adaptive") else atlas["occupied_uv_fraction"],
            "vertex_rows":atlas["serialized_vertex_rows"] if layout in ("paired","adaptive") else atlas["vertex_rows_after"],
            "mesh_buffer_bytes":lods["mesh_buffer_bytes"],"lod_index_bytes":lods["lod_index_bytes"],
            "lod_levels":lods["lod_levels"]}
        if not bad:report["status"]="PASS"
    except Exception as exc:
        bad.append(str(exc))
    if report["status"]!="PASS":
        for path in (dst,root/(layout+"-full")):
            if path.is_dir():logs(path)
    return report


def run_case(args,root,lod,size,triangles):
    root.mkdir()
    result={"family":args.family,"lod":lod,"expected_triangles":triangles,
            "expected_lods":LOD_COUNTS[args.family][lod],"status":"FAIL",
            "promotion":"BLOCKED","candidates":{}}
    src=root/"source";base=root/"reference";full=root/"reference-full";repeat=root/"reference-repeat"
    try:
        a=build(HERE/f"demo_wheel_{args.family}.json",args.blender,args.godot,src,derived_lod=lod)
        result["source"]=a
        require(a["status"]=="BUILT","source build failed")
        sha=digest(src/"staging/asset.glb")
        result["source_sha256"]=sha
        r=stage(src,sha,args.blender,args.godot,base,size,True,True,True)
        result["reference"]=r
        require(r["status"]=="PASS","reference PBR failed")
        require(r["asset"]["triangles"]==triangles,"reference triangle count drift")
        result["reference_lod_audit"]=audit_lod_uv(args.godot,base/"staging")
        first=capture_full_detail(base/"staging",full,args.godot,r["asset"]["sha256"])
        second=capture_full_detail(base/"staging",repeat,args.godot,r["asset"]["sha256"])
        result["reference_captures"]=[first,second]
        result["reference_aa"],stable=exact_image(full/"capture.png",repeat/"capture.png")
        require(stable,"reference A/A unstable")
        for layout in ("independent","paired","adaptive"):
            result["candidates"][layout]=candidate(src,sha,base,full,r,args,root,lod,size,triangles,layout)
        require(digest(src/"staging/asset.glb")==sha and digest(base/"staging/asset.glb")==r["asset"]["sha256"],"reference mutated")
        a,b=(result["candidates"][k] for k in ("independent","paired"))
        if "metrics" in a and "metrics" in b:
            result["paired_minus_independent"]={k:b["metrics"][k]-a["metrics"][k] for k in a["metrics"]}
        c=result["candidates"]["adaptive"]
        if "metrics" in a and "metrics" in c:
            result["adaptive_minus_independent"]={k:c["metrics"][k]-a["metrics"][k] for k in a["metrics"]}
        adaptive=result["candidates"]["adaptive"].get("stage",{})
        if adaptive.get("status")=="PASS" and (root/"adaptive-full").is_dir():
            result["causal_diagnostic"]=diagnose(root,args.godot,size,r,adaptive)
        if all(c["status"]=="PASS" for c in result["candidates"].values()):
            result["status"]="PASS"
    except Exception as exc:
        result["error"]=str(exc)
        for path in (src,base,full,repeat):
            if path.is_dir():logs(path)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=CASES,required=True)
    p.add_argument("--blender",required=True);p.add_argument("--godot",required=True)
    p.add_argument("--workspace",required=True)
    a=p.parse_args()
    w=Path(a.workspace).absolute()
    require(not w.exists() and not w.is_symlink() and w.resolve()==w
            and w!=ROOT and ROOT not in w.parents,"new external workspace required")
    w.mkdir()
    reports=[]
    for lod,size,triangles in CASES[a.family]:
        r=run_case(a,w/f"lod{lod}",lod,size,triangles)
        reports.append(r)
        print("APEX_ATLAS_COMPARISON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
    summary={"family":a.family,"revision":os.getenv("GITHUB_SHA"),"cases":reports,
             "status":"PASS" if all(r["status"]=="PASS" for r in reports) else "FAIL",
             "physical_gpu":"NOT_RUN","promotion":"BLOCKED"}
    (w/"comparison.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    return int(summary["status"]!="PASS")


if __name__=="__main__":
    raise SystemExit(main())
