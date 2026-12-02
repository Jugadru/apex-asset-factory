"""Legacy historical-material explicit-LOD experiment. No promotion or gate replacement."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
from asset_factory.build import HERE,digest
from asset_factory.lod import build_set,DISTANCES
from asset_factory.stage_pbr import stage
from asset_factory.secure_run import run
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs
from asset_factory.legacy_authored_chain import (
    FAMILIES,HISTORICAL,EXPECTED_SWITCH,require,marker,strict_log,
    verify_receipt,verify_chain,capture)
from asset_factory.legacy_authored_profile_probe import import_text,change_profile,profile_params,exact


def compatibility_profile(text):
    params=profile_params(text)
    expected={"meshes/generate_lods":"true","meshes/force_disable_compression":"true",
              "meshes/ensure_tangents":"true","gltf/embedded_image_handling":"1",
              "gltf/texture_map_mode":"1","import_script/path":'""'}
    require(all(params.get(k)==v for k,v in expected.items()),"historical profile mismatch")
    return change_profile(import_text(text),{"meshes/generate_lods":"false"})


def native_run(args,w,script,tail,tag):
    return strict_log(run([args.godot,"--headless","--path",str(w),"--script","res://"+script,"--",*tail],
                          w,w/(tag+".log"),120))


def import_compat(args,w,files,project):
    w.mkdir()
    shutil.copyfile(project,w/"project.godot")
    for name,(src,profile) in files.items():
        shutil.copyfile(src,w/name)
        (w/(name+".import")).write_text(profile)
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(w)],w,w/"import.log",120))
    for name,(src,profile) in files.items():
        actual=profile_params((w/(name+".import")).read_text())
        require(all(actual.get(k)==v for k,v in profile_params(profile).items()),"compat profile drift")
        require(digest(src)==digest(w/name),"compat GLB drift")


def audit(args,w,a,resolution,scene="asset.glb"):
    # Reuse exact original audits, substituting only the input file for bundled readback.
    for name in ("lod_uv_audit.gd","pbr_godot.gd"):
        text=(HERE/name).read_text()
        require(text.count('load("res://asset.glb")')==1,"audit source anchor drift")
        (w/name).write_text(text.replace('load("res://asset.glb")','load("res://'+scene+'")'))
    receipt=marker(native_run(args,w,"lod_uv_audit.gd",[],"audit"),"MESH_AUDIT ")
    verify_receipt(receipt,a["triangles"])
    log=native_run(args,w,"pbr_godot.gd",[str(a["materials"]),str(resolution),"--uv-clean","--normal-maps"],"pbr")
    require(f'APEX_UV_GODOT PASS {a["triangles"]}' in log.splitlines()
            and "APEX_TANGENT_GODOT PASS " in log and "APEX_PBR_GODOT PASS " in log,"native PBR failure")
    return receipt


def fingerprint(args,w,scene):
    name="legacy_compat_fingerprint.gd"
    shutil.copyfile(HERE/name,w/name)
    out=w/"fingerprint.json"
    require(not out.exists(),"new fingerprint required")
    log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(w),
        "--rendering-method","gl_compatibility","--audio-driver","Dummy",
        "--script","res://"+name,"--",scene,str(out)],w,w/"fingerprint.log",120))
    receipt=marker(log,"APEX_COMPAT_FINGERPRINT ")
    data=json.loads(out.read_text())
    require(receipt["meshes"]==len(data["meshes"])>0 and receipt["textures"]==data["unique_textures"]>0,
            "incomplete resource fingerprint")
    return data,digest(out)


def compare_level(args,source,w,level):
    pbr=w/"pbr"
    size=FAMILIES[args.family]
    report=stage(source,digest(source/"staging/asset.glb"),args.blender,args.godot,pbr,size,False,True,True)
    require(report["status"]=="PASS","PBR stage failed")
    a=report["asset"]
    require(a["triangles"]==HISTORICAL[args.family].get(level,a["triangles"])
            and a["uv_degenerate_triangles"]==0 and a["normal_maps"]=="PASS","source PBR regression")
    src=pbr/"staging/asset.glb"
    sha=digest(src)
    require(sha==a["sha256"],"source PBR hash mismatch")
    h=w/"historical"
    capture_full_detail(pbr/"staging",h,args.godot,sha)
    cfg=compatibility_profile((h/"asset.glb.import").read_text())
    c=w/"compat"
    import_compat(args,c,{"asset.glb":(src,cfg)},h/"project.godot")
    shutil.copyfile(HERE/"legacy_authored_capture.gd",c/"legacy_authored_capture.gd")
    native=audit(args,c,a,size)
    first=capture(args,c,"editor","a")
    second=capture(args,c,"editor","b")
    visual={"editor_aa":compare_pngs(first,second,960,540),
            "historical_ab":compare_pngs(h/"capture.png",first,960,540)}
    require(all(exact(x) for x in visual.values()),"historical compatibility visual gate failed")
    before_fp,before_fp_sha=fingerprint(args,c,"asset.glb")
    # Save the imported PackedScene, then copy ONLY the scene into a fresh project.
    shutil.copyfile(HERE/"legacy_fingerprint_bundle.gd",c/"legacy_fingerprint_bundle.gd")
    bundle=c/"asset.scn"
    print("APEX_COMPAT_EDITOR "+json.dumps({"family":args.family,"level":level,
        "triangles":a["triangles"],"native":native,"visual":visual,"status":"PASS"},sort_keys=True),flush=True)
    # GPU texture readback requires a graphical backend; do not use dummy headless.
    log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(c),
        "--rendering-method","gl_compatibility","--audio-driver","Dummy",
        "--script","res://legacy_fingerprint_bundle.gd","--",str(bundle)],c,c/"bundle.log",120))
    embedded=marker(log,"APEX_EMBEDDED_TEXTURES ")
    require(bool(embedded["textures"]) and not embedded["dependencies"],"external bundle dependency")
    require(bundle.is_file() and bundle.stat().st_size>0,"bundle missing")
    isolated=w/"isolated"
    isolated.mkdir()
    shutil.copyfile(h/"project.godot",isolated/"project.godot")
    shutil.copyfile(bundle,isolated/"asset.scn")
    cap=(HERE/"legacy_authored_capture.gd").read_text()
    require(cap.count('load("res://asset.glb")')==1,"capture source anchor drift")
    (isolated/"legacy_authored_capture.gd").write_text(cap.replace('load("res://asset.glb")','load("res://asset.scn")'))
    native_bundle=audit(args,isolated,a,size,"asset.scn")
    require(native_bundle==native,"bundle native receipt drift")
    b1=capture(args,isolated,"editor","a")
    b2=capture(args,isolated,"editor","b")
    visual["bundle_aa"]=compare_pngs(b1,b2,960,540)
    visual["historical_bundle_ab"]=compare_pngs(h/"capture.png",b1,960,540)
    visual["editor_bundle_ab"]=compare_pngs(first,b1,960,540)
    require(all(exact(x) for x in visual.values()),"isolated bundle visual gate failed")
    after_fp,after_fp_sha=fingerprint(args,isolated,"asset.scn")
    require(before_fp==after_fp and before_fp_sha==after_fp_sha,"raw resource fingerprint drift")
    require(digest(src)==digest(c/"asset.glb")==sha and digest(bundle)==digest(isolated/"asset.scn"),"input or bundle drift")
    return {"level":level,"status":"PASS","triangles":a["triangles"],"sha256":sha,
            "maps":a["maps"],"native":native,"bundle_native":native_bundle,
            "bundle_sha256":digest(bundle),"visual":visual,"profile":cfg,"embedded_textures":embedded,
            "resource_fingerprint":{"status":"PASS","sha256":before_fp_sha,"meshes":len(before_fp["meshes"]),
                "unique_textures":before_fp["unique_textures"]},
            "direct_gltf_equivalence":"NOT_RUN","promotion":"BLOCKED"}


def matrix(args):
    require(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==args.candidate_sha,
            "candidate checkout mismatch")
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace required")
    w.mkdir()
    result={"family":args.family,"candidate_sha":args.candidate_sha,"status":"FAIL","promotion":"BLOCKED",
            "historical_520_gate":"UNCHANGED_SEPARATE","direct_gltf_equivalence":"NOT_RUN",
            "serialized_tangents":"NOT_RUN","uv2_atlas":"NOT_RUN","next_gen_16":"NOT_RUN","physical_gpu":"NOT_RUN","levels":[]}
    try:
        source=w/"source"
        built=build_set(HERE/("demo_wheel_"+args.family+".json"),args.blender,args.godot,source,False)
        require(built["status"]=="PASS","source chain failed")
        for level in range(3):
            loc=w/f"level{level}"
            loc.mkdir()
            try:
                row=compare_level(args,source/f"lod{level}",loc,level)
            except Exception as exc:
                row={"level":level,"status":"FAIL","error":str(exc)}
                logs=sorted(loc.rglob("*.log"),key=lambda x:x.stat().st_mtime)
                if logs:row["last_log_tail"]=logs[-1].read_text(errors="replace")[-2000:]
            result["levels"].append(row)
            print("APEX_COMPAT_LEVEL "+json.dumps({"family":args.family,**{k:v for k,v in row.items() if k not in ("maps","profile")}},sort_keys=True),flush=True)
        rows=result["levels"]
        require(all(x["status"]=="PASS" for x in rows),"incomplete compatibility matrix")
        counts=[x["triangles"] for x in rows]
        verify_chain(counts,[x["sha256"] for x in rows],[x["maps"] for x in rows])
        chain=w/"chain"
        # Bundle-only transition test: no original GLBs or external images.
        chain.mkdir()
        shutil.copyfile(w/"level0/historical/project.godot",chain/"project.godot")
        for i in range(3):
            shutil.copyfile(w/f"level{i}/isolated/asset.scn",chain/f"lod{i}.scn")
        switch=(HERE/"legacy_authored_switch.gd").read_text()
        require(switch.count('res://lod%d.glb')==1,"switch source anchor drift")
        (chain/"legacy_authored_switch.gd").write_text(switch.replace('res://lod%d.glb','res://lod%d.scn'))
        result["switch"]=marker(native_run(args,chain,"legacy_authored_switch.gd",list(map(str,counts)),"switch"),"APEX_LOD ")
        require(result["switch"]=={"status":"PASS","distances_m":DISTANCES,"levels":EXPECTED_SWITCH,"visible_roots":1},"bundled transition failure")
        result["status"]="PASS"
    except Exception as exc:
        result["error"]=str(exc)
    finally:
        (w/"compat-chain.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        print("APEX_COMPAT_CHAIN "+json.dumps({k:v for k,v in result.items() if k!="levels"}|
              {"levels":[{k:v for k,v in row.items() if k in ("level","status","triangles","error")} for row in result["levels"]]},sort_keys=True),flush=True)
    return int(result["status"]!="PASS")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=FAMILIES,required=True)
    for k in ("workspace","candidate-sha","blender","godot"):
        p.add_argument("--"+k,required=True)
    sys.exit(matrix(p.parse_args()))
