"""Execute bounded native UV atlas QA on original vehicle requests, no promotion."""
import argparse
import json
import os
from pathlib import Path
import sys
import shutil
import subprocess
from asset_factory.build import build, HERE, digest
from asset_factory.stage_pbr import stage
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs

CASES={"2012":((0,256,11804),(1,256,6844),(2,256,4252)),
       "gt":((0,256,15080),(2,512,4904)),
       "endurance":((0,256,15116),)}

LOD_COUNTS = {"2012": {0: 109, 1: 65, 2: 45},
              "gt": {0: 125, 2: 53}, "endurance": {0: 123}}


def audit_lod_uv(godot, staging):
    script = "lod_uv_audit.gd"
    shutil.copyfile(HERE / script, staging / script)
    result = subprocess.run(
        [godot, "--headless", "--path", str(staging), "--script", f"res://{script}"],
        capture_output=True, text=True, check=True, timeout=60,
    )
    if "ERROR:" in result.stderr:
        raise ValueError(result.stderr)
    reports = [line.removeprefix("MESH_AUDIT ") for line in result.stdout.splitlines()
               if line.startswith("MESH_AUDIT ")]
    if len(reports) != 1:
        raise ValueError("Expected one Godot LOD audit report")
    return json.loads(reports[0])


def logs(w):
    for path in sorted(w.glob("*.log")):
        text=path.read_text(errors="replace")
        print(f"--- {path.name} ---\n{text[-20000:]}",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=CASES,required=True)
    p.add_argument("--blender",required=True);p.add_argument("--godot",required=True)
    p.add_argument("--workspace",required=True)
    args=p.parse_args()
    w=Path(args.workspace).resolve();w.mkdir(exist_ok=False)
    request=HERE/f"demo_wheel_{args.family}.json"
    results=[];failed=False
    for lod,size,triangles in CASES[args.family]:
        src=w/f"lod{lod}-source";dst=w/f"lod{lod}-atlas"
        result={"family":args.family,"lod":lod,"texture_size":size,"expected_triangles":triangles,"status":"FAIL"}
        violations = []
        try:
            a=build(request,args.blender,args.godot,src,derived_lod=lod)
            result["source"]=a
            if a["status"]!="BUILT":raise ValueError("original build failed")
            source_sha=digest(src/"staging/asset.glb")
            # LOD0 A/B render captures remain ephemeral. No asset publication.
            baseline=w/f"lod{lod}-baseline"
            old=stage(src,source_sha,args.blender,args.godot,baseline,size,True,True,True) if lod==0 else None
            if old is not None:
                result["baseline"]=old
                if old["status"]!="PASS":raise ValueError("baseline PBR failed")
            r=stage(src,source_sha,args.blender,args.godot,dst,size,lod==0,True,True,True,2048)
            result["atlas"]=r
            if r["status"]!="PASS":raise ValueError("atlas native stage failed")
            if r["asset"]["triangles"]!=triangles:raise ValueError("historical triangle count drift")
            lod_audit = audit_lod_uv(args.godot, dst / "staging")
            result["lod_uv0"] = lod_audit
            expected_lods = LOD_COUNTS[args.family][lod]
            if lod_audit["lod_levels"] != expected_lods:
                violations.append(f"expected {expected_lods} LODs, got {lod_audit['lod_levels']}")
            if lod_audit["base_uv0_degenerate"] or lod_audit["lod_uv0_degenerate"]:
                violations.append("Godot UV0 has degenerate triangles")
            for report in ("blender_uv_precision", "godot_uv_precision"):
                if r[report]["subpixel_altitude_triangles"]:
                    violations.append(f"{report}: UV2 has subpixel triangles")
            if old is not None:
                if old["asset"]["maps"]!=r["asset"]["maps"]:raise ValueError("PBR map regression")
                # Keep the existing exact file gate and independently decode pixels.
                default_ab=compare_pngs(baseline/"staging/capture.png",dst/"staging/capture.png",960,540)
                result["default_ab"]=default_ab
                result["capture_hash_equal"]=default_ab["png_sha256_equal"]
                # Independent A/A capture at the same explicit source LOD, using fresh imports.
                before_full=capture_full_detail(baseline/"staging",w/f"lod{lod}-baseline-full-detail",args.godot,old["asset"]["sha256"])
                repeat_full=capture_full_detail(baseline/"staging",w/f"lod{lod}-baseline-full-detail-repeat",args.godot,old["asset"]["sha256"])
                aa=compare_pngs(w/f"lod{lod}-baseline-full-detail/capture.png",w/f"lod{lod}-baseline-full-detail-repeat/capture.png",960,540)
                result["full_detail_aa"]=aa
                result["full_detail_aa_captures"]={"first":before_full,"repeat":repeat_full}
                if aa["pixel_identity"]!="PASS" or not aa["png_sha256_equal"]:
                    raise ValueError("full-detail A/A unstable; A/B not interpretable")
                after_full=capture_full_detail(dst/"staging",w/f"lod{lod}-atlas-full-detail",args.godot,r["asset"]["sha256"])
                result["full_detail_captures"]={"baseline":before_full,"atlas":after_full}
                full_ab=compare_pngs(w/f"lod{lod}-baseline-full-detail/capture.png",w/f"lod{lod}-atlas-full-detail/capture.png",960,540)
                result["full_detail_ab"]=full_ab
                result["full_detail_capture_hash_equal"]=full_ab["png_sha256_equal"]
                result["full_detail_pixel_identity"]=full_ab["pixel_identity"]
                result["visual_review"]="NOT_RUN"
                if default_ab["pixel_identity"]!="PASS":
                    violations.append("default A/B pixels differ")
                if not default_ab["png_sha256_equal"]:
                    violations.append("default A/B PNG bytes differ")
                if full_ab["pixel_identity"]!="PASS":
                    violations.append("full-detail A/B pixels differ")
                if not full_ab["png_sha256_equal"]:
                    violations.append("full-detail A/B PNG bytes differ")
            if violations:
                raise ValueError(", ".join(violations))
            result["status"]="PASS"
        except Exception as exc:
            failed=True;result["error"]=str(exc)
            for d in (src,w/f"lod{lod}-baseline",dst,w/f"lod{lod}-baseline-full-detail",w/f"lod{lod}-baseline-full-detail-repeat",w/f"lod{lod}-atlas-full-detail"):
                if d.exists():logs(d)
        finally:
            results.append(result)
            print("APEX_NATIVE_ATLAS_CASE "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    print("APEX_NATIVE_ATLAS_SUMMARY "+json.dumps({"family":args.family,"revision":os.getenv("GITHUB_SHA"),"cases":[{"lod":r["lod"],"status":r["status"],"full_detail_pixel_identity":r.get("full_detail_pixel_identity","NOT_RUN")} for r in results],"status":"FAIL" if failed else "PASS","physical_gpu":"NOT_RUN","promotion":"BLOCKED"}),flush=True)
    return int(failed)

if __name__=="__main__":sys.exit(main())
