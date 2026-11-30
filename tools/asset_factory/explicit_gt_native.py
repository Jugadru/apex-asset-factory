"""Native partial GT explicit LOD bundle. No fabricated LOD3 and no promotion."""
import argparse
import json
from pathlib import Path
import shutil

from asset_factory.build import build, HERE, ROOT, digest, dump, read_request
from asset_factory.stage_pbr import stage
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs
from asset_factory.visual_isolation import isolate
from asset_factory.tangent_recovery import diagnose
from asset_factory.secure_run import run
from asset_factory.validate_glb import require
from asset_factory.native_atlas_qa import logs

PROJECT='[application]\nconfig/name="APEX Explicit GT"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n[importer_defaults]\nscene={\n"meshes/force_disable_compression": true,\n"meshes/generate_lods": false\n}\n'


def verify_import_policy(path):
    lines=Path(path).read_text().splitlines()
    for key,value in (("meshes/force_disable_compression","true"),("meshes/generate_lods","false")):
        require([x.split("=",1)[1] for x in lines if x.startswith(key+"=")]==[value],
                "explicit LOD import policy: "+key)


def validate_native_receipt(receipt,expected):
    require(type(receipt) is dict and receipt.get("missing_lod3_rejected") is True,"incomplete bundle accepted")
    require(receipt.get("triangles")==expected and all(a>b for a,b in zip(expected,expected[1:])),
            "native triangle count or ordering")
    require(receipt.get("automatic_lods")==[0,0,0],"automatic LOD unexpectedly present")
    require(receipt.get("wheel_world_pivots")=="PASS" and receipt.get("material_interfaces")=="PASS",
            "world pivot or material interface drift")
    require(receipt.get("native_uv_tangents")=="PASS","combined native UV/tangent regression")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender",required=True);p.add_argument("--godot",required=True)
    p.add_argument("--workspace",required=True)
    args=p.parse_args()
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and w!=ROOT and ROOT not in w.parents,"new external workspace required")
    w.mkdir()
    report={"status":"FAIL","promotion":"BLOCKED","family":"gt","lod3":"MISSING",
            "full_bundle":"BLOCKED","baking":"NOT_RUN","performance":"NOT_RUN","levels":[]}
    request=HERE/"demo_wheel_gt.json"
    req=read_request(request)
    try:
        for level in range(3):
            src=w/f"source{level}";reference=w/f"reference{level}";candidate=w/f"candidate{level}"
            row={"level":level,"status":"FAIL"};report["levels"].append(row)
            try:
                a=build(request,args.blender,args.godot,src,derived_lod=level)
                row["source"]=a
                require(a["status"]=="BUILT","GT source failed")
                sha=digest(src/"staging/asset.glb")
                row["source_sha256"]=sha
                r=stage(src,sha,args.blender,args.godot,reference,512,False,True,True)
                row["reference"]=r
                require(r["status"]=="PASS","GT reference failed")
                c=stage(src,sha,args.blender,args.godot,candidate,512,False,True,True,True,2048,atlas_layout="adaptive")
                row["candidate"]=c
                require(c["status"]=="PASS","GT adaptive stage failed: "+str(c.get("error")))
                require(c["asset"]["triangles"]==r["asset"]["triangles"] and c["asset"]["maps"]==r["asset"]["maps"],
                        "source counts or maps drift")
                for engine in ("blender","godot"):
                    uv=c[engine+"_uv_precision"]
                    require(uv["precision_gate"]=="PASS" and uv["uv2_overlap"]=="PASS" and uv["subpixel_altitude_triangles"]==0,
                            engine+" UV2 gate")
                row["triangles"]=c["asset"]["triangles"]
                if level in (0,2):
                    require(row["triangles"]=={0:15080,2:4904}[level],"historical GT triangle drift")
                aa=w/f"aa{level}";repeat=w/f"repeat{level}";bb=w/f"bb{level}"
                capture_full_detail(reference/"staging",aa,args.godot,r["asset"]["sha256"])
                capture_full_detail(reference/"staging",repeat,args.godot,r["asset"]["sha256"])
                row["aa"]=compare_pngs(aa/"capture.png",repeat/"capture.png",960,540)
                require(row["aa"]["pixel_identity"]=="PASS" and row["aa"]["png_sha256_equal"],"unstable reference")
                capture_full_detail(candidate/"staging",bb,args.godot,c["asset"]["sha256"])
                row["ab"]=compare_pngs(aa/"capture.png",bb/"capture.png",960,540)
                row["visual_gate"]="PASS" if row["ab"]["pixel_identity"]=="PASS" and row["ab"]["png_sha256_equal"] else "FAIL"
                row["status"]="NATIVE_IMPORT_PASS"
                try:
                    row["visual_isolation"]=isolate(reference/"staging",candidate/"staging",r["asset"]["sha256"],c["asset"]["sha256"],aa/"capture.png",bb/"capture.png",w/f"isolation{level}",args.godot)
                except Exception as exc:
                    row["visual_isolation"]={"status":"FAIL","error":str(exc),"promotion":"BLOCKED"}
                try:
                    row["tangent_recovery"]=diagnose(reference/"staging",candidate/"staging",r["asset"]["sha256"],c["asset"]["sha256"],aa/"capture.png",bb/"capture.png",w/f"tangent{level}",args.godot)
                except Exception as exc:
                    row["tangent_recovery"]={"status":"FAIL","error":str(exc),"promotion":"BLOCKED"}
                    for path in sorted((w/f"tangent{level}").glob("*")):
                        if path.is_dir():logs(path)
            except Exception as exc:
                row["error"]=str(exc)
                for d in (src,reference,candidate):
                    if d.is_dir():logs(d)
            print("APEX_GT_EXPLICIT_LEVEL "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
        require(all(r["status"]=="NATIVE_IMPORT_PASS" for r in report["levels"]),"one or more GT levels failed")
        expected=[r["triangles"] for r in report["levels"]]
        combined=w/"combined";combined.mkdir()
        (combined/"project.godot").write_text(PROJECT)
        for name in ("explicit_lod_controller.gd","explicit_gt_fixture.gd"):shutil.copyfile(HERE/name,combined/name)
        for i,row in enumerate(report["levels"]):
            src=w/f"candidate{i}"/"staging/asset.glb";dst=combined/f"lod{i}.glb"
            require(digest(src)==row["candidate"]["asset"]["sha256"],"candidate hash drift")
            shutil.copyfile(src,dst)
            require(digest(dst)==digest(src),"copy hash drift")
        g=str(Path(args.godot).resolve(strict=True))
        log=run([g,"--headless","--path",str(combined),"--editor","--import"],combined,combined/"import.log",120)
        require(not any(s in log for s in ("ERROR:","SCRIPT ERROR","Parse Error:")),"explicit GT import failed")
        for i in range(3):verify_import_policy(combined/f"lod{i}.glb.import")
        log=run([g,"--headless","--path",str(combined),"--script","res://explicit_gt_fixture.gd"],combined,combined/"fixture.log",120)
        require(not any(s in log for s in ("ERROR:","SCRIPT ERROR","Parse Error:")),"GT fixture error")
        lines=[x.removeprefix("APEX_GT_EXPLICIT_NATIVE ") for x in log.splitlines() if x.startswith("APEX_GT_EXPLICIT_NATIVE ")]
        require(len(lines)==1,"missing native receipt")
        report["combined"]=json.loads(lines[0])
        validate_native_receipt(report["combined"],expected)
        for i,row in enumerate(report["levels"]):
            require(digest(combined/f"lod{i}.glb")==row["candidate"]["asset"]["sha256"],"combined asset changed")
        require(all(r["visual_isolation"]["status"]=="DIAGNOSTIC_COMPLETE" for r in report["levels"]),"visual isolation incomplete")
        require(all(r["tangent_recovery"]["status"]=="DIAGNOSTIC_COMPLETE" for r in report["levels"]),"tangent recovery diagnostic incomplete")
        report["status"]="PARTIAL_NATIVE_PASS"
        report["visual_gate"]="PASS" if all(r["visual_gate"]=="PASS" for r in report["levels"]) else "FAIL"
    except Exception as exc:
        report["error"]=str(exc)
        if (w/"combined").is_dir():logs(w/"combined")
    dump(w/"gt-explicit-report.json",report)
    print("APEX_GT_EXPLICIT_SUMMARY "+json.dumps({k:v for k,v in report.items() if k!="levels"},sort_keys=True,allow_nan=False),flush=True)
    # A successful experiment is not a vehicle approval. Missing LOD3 and visual
    # differences are explicitly reported; full_bundle is always BLOCKED.
    return int(report["status"]!="PARTIAL_NATIVE_PASS")


if __name__=="__main__":
    raise SystemExit(main())
