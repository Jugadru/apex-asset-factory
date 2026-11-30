"""Native persisted tangent matrix: six historical cases plus prior GT coverage."""
import argparse
import json
from pathlib import Path
import shutil

from asset_factory.build import build, HERE, ROOT, digest, dump, read_request
from asset_factory.stage_pbr import stage
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs
from asset_factory.secure_run import run
from asset_factory.validate_glb import require
from asset_factory.serialized_tangents import append_tangents
from asset_factory.residual_pixels import diagnose
from asset_factory.persist_order import persist
from asset_factory.paired_native_uv_audit import verify_import
from asset_factory.native_atlas_qa import logs, CASES

# Preserve both the historical texture configurations and all three already
# homologated GT tests at 512. GT LOD0 has two distinct texture configurations.
MATRIX={**CASES,"gt":(*CASES["gt"],(0,512,15080),(1,512,8168))}


def case_id(level,size):
    return f"lod{level}-tex{size}"


def stable(staging,sha,w,godot):
    capture_full_detail(staging,w,godot,sha)
    repeat=w.with_name(w.name+"-repeat")
    capture_full_detail(staging,repeat,godot,sha)
    aa=compare_pngs(w/"capture.png",repeat/"capture.png",960,540)
    require(aa["pixel_identity"]=="PASS" and aa["png_sha256_equal"],"capture A/A unstable")
    return w/"capture.png",aa


def native_check(staging,level,w,args,candidate_report,req,size):
    # Fresh capture workspace contains the actual editor-imported asset.
    g=str(Path(args.godot).resolve(strict=True));b=str(Path(args.blender).resolve(strict=True))
    expected=str(candidate_report["asset"]["materials"])
    target=staging/"asset.glb"
    opts=["--uv-clean","--normal-maps"]
    if level=="atlas":opts+=["--uv-atlas","--uv-audit-output",str(w/"blender-uv.json")]
    log=run([b,"--background","--factory-startup","--python-exit-code","1","--python",str(HERE/"pbr_blender.py"),"--",str(target),expected,str(size),*opts],w,w/"blender.log",120)
    require("APEX_PBR_BLENDER PASS" in log and "APEX_TANGENT_BLENDER PASS" in log,"Blender tangent/PBR gate")
    shutil.copyfile(HERE/"pbr_godot.gd",staging/"pbr_godot.gd")
    opts=["--uv-clean","--normal-maps"]
    if level=="atlas":opts+=["--uv-atlas","--uv-audit-output",str(w/"godot-uv.json")]
    log=run([g,"--headless","--path",str(staging),"--script","res://pbr_godot.gd","--",expected,str(size),*opts],w,w/"godot.log",60)
    require("APEX_PBR_GODOT PASS" in log and "APEX_TANGENT_GODOT PASS" in log and "ERROR:" not in log,"Godot tangent/PBR gate")
    receipt={"blender":"PASS","godot":"PASS","normal_maps":"PASS"}
    if level=="atlas":
        original=w.parent/"candidate"/"repaired.glb";atlas=w.parent/"candidate"/"atlas.glb"
        for engine,flip in (("blender",True),("godot",False)):
            uv=verify_import(original,atlas,w/(engine+"-uv.json"),candidate_report["uv_repair"]["sha256"],
                             candidate_report["uv_atlas"]["sha256"],req["triangle_budget"],2048,flip_v=flip,adaptive=True)
            require(uv["precision_gate"]=="PASS" and uv["uv2_overlap"]=="PASS" and uv["subpixel_altitude_triangles"]==0,"native UV2 gate")
            receipt[engine+"_uv_precision"]=uv
    return receipt


def case(args,w,family,level,size,triangles,req):
    w.mkdir()
    result={"family":family,"level":level,"texture_size":size,"expected_triangles":triangles,"status":"FAIL","promotion":"BLOCKED"}
    try:
        src=w/"source";ref=w/"reference";cand=w/"candidate"
        a=build(HERE/f"demo_wheel_{family}.json",args.blender,args.godot,src,derived_lod=level)
        require(a["status"]=="BUILT","original vehicle build")
        sha=digest(src/"staging/asset.glb")
        r=stage(src,sha,args.blender,args.godot,ref,size,False,True,True)
        c=stage(src,sha,args.blender,args.godot,cand,size,False,True,True,True,2048,atlas_layout="adaptive")
        require(r["status"]==c["status"]=="PASS","original native staging")
        require(r["asset"]["maps"]==c["asset"]["maps"] and r["asset"]["triangles"]==c["asset"]["triangles"]==triangles,"historical triangle or map drift")
        result["triangles"]=triangles
        result["atlas_metrics"]=c["uv_atlas"]["paired"]
        result["atlas_distortion"]=c["uv_atlas"]["adaptive_uv2"]
        rs=ref/"staging";cs=cand/"staging"
        raw=(rs/"asset.glb").read_bytes()
        require(digest(rs/"asset.glb")==r["asset"]["sha256"] and digest(cs/"asset.glb")==c["asset"]["sha256"],"source hash")
        pre=w/"prepack";pre.mkdir()
        (pre/"project.godot").write_text('[application]\nconfig/name="Tangent prepack"\n')
        shutil.copyfile(HERE/"prepack_tangents.gd",pre/"prepack_tangents.gd")
        g=str(Path(args.godot).resolve(strict=True))
        log=run([g,"--headless","--path",str(pre),"--script","res://prepack_tangents.gd","--",str(rs/"asset.glb"),str(pre/"rows.json")],pre,pre/"prepack.log",120)
        require("APEX_PREPACK_TANGENTS PASS" in log and "ERROR:" not in log,"prepack extraction")
        native=json.loads((pre/"rows.json").read_text())
        baseline,aa=stable(rs,r["asset"]["sha256"],w/"baseline",g)
        old,old_aa=stable(cs,c["asset"]["sha256"],w/"old",g)
        result["original_ab"]=compare_pngs(baseline,old,960,540)
        for label,parent,report in (("reference",rs,r),("atlas",cs,c)):
            staged=w/(label+"-explicit");staged.mkdir()
            output,receipt=append_tangents((parent/"asset.glb").read_bytes(),raw,native)
            (staged/"asset.glb").write_bytes(output)
            for name in ("project.godot","staging.gd"):shutil.copyfile(parent/name,staged/name)
            capture=w/(label+"-capture")
            image,aa=stable(staged,receipt["sha256"],capture,g)
            check=w/(label+"-native");check.mkdir()
            receipt["native_checks"]=native_check(capture,label,check,args,report,req,size)
            require(digest(capture/"asset.glb")==receipt["sha256"] and digest(staged/"asset.glb")==receipt["sha256"],"corrected GLB changed during native checks")
            receipt["aa"]=aa
            receipt["ab"]=compare_pngs(baseline,image,960,540)
            receipt["native"]="PASS"
            result[label]=receipt
        require(digest(rs/"asset.glb")==r["asset"]["sha256"] and digest(cs/"asset.glb")==c["asset"]["sha256"],"parent changed")
        result["status"]="PASS" if all(result[k]["ab"]["pixel_identity"]=="PASS" and result[k]["ab"]["png_sha256_equal"] for k in ("reference","atlas")) else "FAIL"
        if result["status"]=="FAIL" and result["reference"]["ab"]["pixel_identity"]=="PASS":
            result["residual_pixels"]=diagnose(w/"reference-explicit",w/"atlas-explicit",
                result["reference"]["sha256"],result["atlas"]["sha256"],baseline,w/"atlas-capture/capture.png",
                w/"residual",g)
            # Diagnostic runtime intervention does not replace the persisted GLB gate.
        # Keep the GLB gate independently visible, and test a native saved
        # explicit asset for every configuration, including earlier passes.
        result["standalone_glb_visual_gate"]=result["status"]
        if result["reference"]["ab"]["pixel_identity"]=="PASS" and result["reference"]["ab"]["png_sha256_equal"]:
            result["persistent_order"]=persist(w/"reference-explicit",w/"atlas-explicit",
                result["reference"]["sha256"],result["atlas"]["sha256"],baseline,w/"persistent",g,triangles)
        # No automatic promotion: even a native-scene PASS is not standalone GLB PASS.


    except Exception as exc:
        result["status"]="FAIL"
        result["error"]=str(exc)
        for log in sorted((w/"persistent").glob("**/*.log")):
            print("--- "+str(log)+" ---\\n"+log.read_text(errors="replace")[-5000:],flush=True)
        for path in w.iterdir():
            if path.is_dir():logs(path)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=MATRIX,required=True)
    p.add_argument("--blender",required=True);p.add_argument("--godot",required=True);p.add_argument("--workspace",required=True)
    args=p.parse_args();w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and w!=ROOT and ROOT not in w.parents,"new external workspace")
    w.mkdir();req=read_request(HERE/f"demo_wheel_{args.family}.json")
    results=[]
    for level,size,triangles in MATRIX[args.family]:
        r=case(args,w/case_id(level,size),args.family,level,size,triangles,req);results.append(r)
        print("APEX_SERIALIZED_TANGENTS "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
    summary={"family":args.family,"physical_gpu":"NOT_RUN","baking":"NOT_RUN","explicit_lod3":"NOT_RUN","status":"PASS" if all(r["status"]=="PASS" for r in results) else "FAIL","levels":results,"promotion":"BLOCKED"}
    dump(w/"summary.json",summary)
    print("APEX_SERIALIZED_MATRIX "+json.dumps({"family":args.family,"status":summary["status"],"cases":[{"level":r["level"],"size":r["texture_size"],"status":r["status"],"persistent_order":r.get("persistent_order",{}).get("status","NOT_RUN")} for r in results],"promotion":"BLOCKED"},sort_keys=True),flush=True)
    return int(summary["status"]!="PASS")


if __name__=="__main__":
    raise SystemExit(main())
