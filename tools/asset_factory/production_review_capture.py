"""Recover exact review candidates in the existing CI workspace; no GLB upload.

A qualified current GLB is not necessarily the originally locked GLB.
Render each exact match; retain explicit mismatch evidence, never update the lock.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.legacy_compat_chain import verify_compatibility_profile
from asset_factory.pixel_compare import _decode
from asset_factory.secure_run import run

def match_identity(expected,actual):
    return all(expected[k]==actual[k] for k in
        ("level","sha256","bytes","triangles","components","materials","material_route","workspace_path"))

def image_receipt(path):
    pixels,sha=_decode(path,960,540)
    corner=pixels[:3]
    foreground=sum(max(abs(a-b) for a,b in zip(pixels[i:i+3],corner))>12
                   for i in range(0,len(pixels),4))
    require(5000<=foreground<=960*540-5000,"capture empty or background missing")
    return {"sha256":sha,"width":960,"height":540,"non_background_pixels":foreground}

def capture(args,w,source,e,out):
    out.mkdir()
    # No GLB is placed in the retained evidence folder.
    loc=w/"review-render-work"/f"lod{e['level']}"
    loc.mkdir(parents=True)
    editor=loc/"editor";editor.mkdir()
    for name in ("asset.glb","asset.glb.import","project.godot"):
        shutil.copyfile(source.parent/name,editor/name)
    require(digest(editor/"asset.glb")==e["sha256"],"capture source copy drift")
    verify_compatibility_profile(editor/"asset.glb.import")
    log=strict_log(run([args.godot,"--headless","--editor","--import","--path",str(editor)],
        editor,editor/"import.log",120))
    verify_compatibility_profile(editor/"asset.glb.import")
    script=(HERE/"legacy_authored_capture.gd").read_text()
    anchor="Vector3(6, 4.5, -7)"
    require(script.count(anchor)==1,"camera anchor drift")
    results={}
    for view,offset in (("front",anchor),("rear","Vector3(-6, 4.5, 7)")):
        gd=editor/("review-"+view+".gd")
        gd.write_text(script.replace(anchor,offset))
        png=out/("godot-"+view+".png")
        log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(editor),
            "--rendering-method","gl_compatibility","--audio-driver","Dummy",
            "--script",str(gd),"--","editor",str(png)],editor,editor/("capture-"+view+".log"),90))
        marker(log,"APEX_IMPORT ")
        results[png.name]=image_receipt(png)
    blender=loc/"blender";blender.mkdir()
    log=run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
        "--python",str(HERE/"production_review_render_blender.py"),"--",str(editor/"asset.glb"),
        str(out),str(e["triangles"])],blender,blender/"render.log",220)
    require("APEX_REVIEW_BLENDER PASS "+str(e["triangles"]) in log,"Blender capture receipt missing")
    for view in ("front","rear"):
        png=out/("blender-"+view+".png")
        results[png.name]=image_receipt(png)
    require(digest(source)==digest(editor/"asset.glb")==e["sha256"],"capture mutated GLB")
    for p in [editor/"import.log",editor/"capture-front.log",editor/"capture-rear.log",blender/"render.log"]:
        shutil.copyfile(p,out/p.name)
    return results

def archived_2012_reference(args,raw,loc,budget):
    """Rebuild the uncorrected control from the same archived raw bytes."""
    from asset_factory.uv_repair import repair
    from asset_factory.material_factory import generate
    from asset_factory.atlas_capture import capture_full_detail
    from asset_factory.legacy_authored_chain import FAMILIES,capture as native_capture
    from asset_factory.legacy_compat_chain import compatibility_profile,native_audit
    from asset_factory.legacy_authored_profile_probe import exact
    from asset_factory.pixel_compare import compare_pngs
    source_sha=digest(raw)
    loc.mkdir()
    repaired=loc/"repaired.glb"
    rr=repair(raw,repaired,source_sha,budget)
    staging=loc/"staging";staging.mkdir()
    asset=generate(repaired,rr["sha256"],staging/"asset.glb",budget,FAMILIES[args.family],True)
    require(asset["uv_degenerate_triangles"]==0 and asset["normal_maps"]=="PASS",
            "archival reference PBR gate")
    (staging/"project.godot").write_text('[application]\nconfig/name="APEX archived reference"\n[display]\nwindow/size/viewport_width=960\nwindow/size/viewport_height=540\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    shutil.copyfile(HERE/"staging.gd",staging/"staging.gd")
    history=loc/"historical";repeat=loc/"historical-repeat"
    for h in (history,repeat):capture_full_detail(staging,h,args.godot,asset["sha256"])
    editor=loc/"editor";editor.mkdir()
    shutil.copyfile(staging/"asset.glb",editor/"asset.glb")
    shutil.copyfile(history/"project.godot",editor/"project.godot")
    (editor/"asset.glb.import").write_text(compatibility_profile((history/"asset.glb.import").read_text()))
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(editor)],
        editor,editor/"import.log",120))
    verify_compatibility_profile(editor/"asset.glb.import")
    mesh=native_audit(args,editor,asset)
    first=native_capture(args,editor,"editor","a");second=native_capture(args,editor,"editor","b")
    comparisons={k:compare_pngs(x,y,960,540) for k,x,y in (
        ("historical_aa",history/"capture.png",repeat/"capture.png"),
        ("editor_aa",first,second),("historical_editor",history/"capture.png",first))}
    require(all(exact(v) for v in comparisons.values()),"archival reference exact visual gate")
    require(digest(raw)==source_sha and digest(editor/"asset.glb")==asset["sha256"],
            "archival reference source drift")
    (loc/"receipt.json").write_text(json.dumps({"status":"PASS","source_sha256":source_sha,
        "asset_sha256":asset["sha256"],"mesh":mesh,"visual":comparisons,
        "scope":"uncorrected same archival source; zero pixel tolerance","promotion":"BLOCKED"},
        indent=2,sort_keys=True,allow_nan=False)+"\n")
    return first


def recover_2012(args,w,expected,locked_motion):
    from types import SimpleNamespace
    from asset_factory.build import read_request
    from asset_factory.production_archived_uv0 import restore_2012,restore_2012_lod0
    from asset_factory.connected_uv2_steering_vehicle_copy import qualify
    from asset_factory.production_review_manifest import inspect_review_glb,articulation,verify_articulation
    level=expected["level"]
    require(args.family=="2012" and level in (0,1),"2012 archival recovery scope")
    loc=w/"identity-diagnostics"/f"lod{level}";loc.mkdir(parents=True)
    original=w/"source"/f"lod{level}"/"staging/asset.glb"
    request=original.parent.parent/"request.json"
    budget=read_request(request)["triangle_budget"]
    isolated=loc/"archived-source";(isolated/"staging").mkdir(parents=True)
    shutil.copyfile(request,isolated/"request.json")
    raw=isolated/"staging/asset.glb"
    receipt=(restore_2012_lod0 if level==0 else restore_2012)(original,raw,budget)
    (loc/"archive-source.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    reference=archived_2012_reference(args,raw,loc/"archived-reference",budget)
    from asset_factory.pixel_compare import compare_pngs
    diagnostic=loc/"cross-source-diagnostic";diagnostic.mkdir()
    (diagnostic/"receipt.json").write_text(json.dumps({
        "scope":"current raw versus archival raw; informational, not steering-only control",
        "comparison":compare_pngs(w/f"level{level}/editor/editor-a.png",reference,960,540),
        "promotion":"BLOCKED"},indent=2,sort_keys=True,allow_nan=False)+"\n")
    native=loc/"recovered-native"
    row=qualify(SimpleNamespace(**vars(args),layout="connected"),raw,
        w/"intelligent-0-1/a-raw.glb",native,level,reference)
    if level==0:
        require(row["splice"]["copy_sha256"]=="2eaad65189dc431ac93778962fcbbd695cb1fade98a82ea1c7b3f2b1d8d1e3d7"
                and row["uv0"]["sha256"]=="49e76dfa6715aa147970b6504932b78b2099b66ec30933b983bb2361e303ed5a",
                "2012 LOD0 historical corrected source/pre-atlas identity")
    candidate=native/"editor/asset.glb"
    require(row["status"]=="PASS" and row["candidate_sha256"]==expected["sha256"]==digest(candidate)
            and candidate.stat().st_size==expected["bytes"],"2012 final archive identity")
    qa,parts=inspect_review_glb(candidate.read_bytes(),budget)
    require(qa["triangles"]==expected["triangles"] and len(parts["transforms"])==expected["components"]
            and sorted({k[1] for k in parts["parts"]})==expected["materials"],"2012 archive inventory")
    verify_articulation(locked_motion["corners"],articulation(parts))
    verify_compatibility_profile(candidate.parent/"asset.glb.import")
    return candidate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("workspace","family","blender","godot","candidate-sha"):p.add_argument("--"+k,required=True)
    p.add_argument("--vault-root",type=Path,help="existing owner-only LOCAL vault; forbidden in public CI")
    args=p.parse_args()
    w=Path(args.workspace).resolve(strict=True)
    lock=json.loads((ROOT/"docs/production-03b-review-lock.json").read_text())
    actual=json.loads((w/"production-review.json").read_text())
    require(lock["schema"]==actual["schema"]==1 and lock["approval"]=="PENDING_HUMAN_REVIEW","lock schema/approval")
    require(actual["status"]=="PASS" and actual["candidate_sha"]==args.candidate_sha
            and actual["family"]==args.family,"qualified review provenance")
    expected=lock["families"][args.family]["levels"]
    require([e["level"] for e in expected]==[e["level"] for e in actual["levels"]]==[0,1,2],"level coverage")
    vault=None
    if args.vault_root is not None:
        from asset_factory.production_asset_vault import Vault
        vault=Vault(args.vault_root,ROOT/"docs/production-03b-review-lock.json")
    out=w/"review-captures";out.mkdir()
    rows=[]
    for e,a in zip(expected,actual["levels"]):
        row={"level":e["level"],"expected_sha256":e["sha256"],"actual_sha256":a["sha256"],
             "identity":"FAIL","capture":"NOT_RUN"}
        rows.append(row)
        try:
            source=w/a["workspace_path"]
            require(source.resolve()==source and w in source.parents and source.is_file()
                    and source.stat().st_size==a["bytes"] and digest(source)==a["sha256"],"actual GLB bytes drift")
            from asset_factory.production_identity_trials import PRE_ATLAS,run_trials
            if (args.family,e["level"]) in PRE_ATLAS:
                trial,recovered=run_trials(args,w,e,a,lock["families"][args.family]["articulation_static"])
                row["identity_diagnostics"]={"status":trial["status"],"recovery":trial["recovery"],
                    "receipt":f"identity-diagnostics/lod{e['level']}/identity-trials.json"}
                require(trial["status"]=="MEASURED","controlled identity diagnostics incomplete")
                if recovered is not None:
                    row["initial_actual_sha256"]=a["sha256"]
                    source=recovered
                    a=e
                    row["actual_sha256"]=digest(source)
                    row["recovery"]="EXACT_MATCH"
            if args.family=="2012" and e["level"] in (0,1) and not match_identity(e,a):
                row["initial_actual_sha256"]=a["sha256"]
                source=recover_2012(args,w,e,lock["families"][args.family]["articulation_static"])
                a=e
                row["actual_sha256"]=digest(source)
                row["recovery"]="ARCHIVAL_EXACT_MATCH"
            if not match_identity(e,a):
                row["error"]="locked candidate differs; no approval capture"
                continue
            row["identity"]="PASS"
            row["images"]=capture(args,w,source,a,out/f"lod{e['level']}")
            row["capture"]="PASS"
            if vault is not None:
                row["vault"]=vault.deposit(args.family,e["level"],source)
        except Exception as exc:
            row["capture"]="FAIL";row["error"]=str(exc)
    result={"schema":1,"family":args.family,"candidate_sha":args.candidate_sha,
            "lock_source_sha":lock["source_sha"],"lock_native_run":lock["native_run"],
            "status":"PASS" if all(r["identity"]==r["capture"]=="PASS" for r in rows) else "FAIL",
            "levels":rows,"human_review":"NOT_RUN","publication":"BLOCKED","promotion":"BLOCKED",
            "scope":"real Blender CPU Cycles and Godot Compatibility software captures; not physical GPU benchmark"}
    (out/"recovery.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("APEX_REVIEW_RECOVERY "+json.dumps(result,sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

if __name__=="__main__":sys.exit(main())
