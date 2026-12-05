"""Independent legacy visual compatibility candidate, not a Next-Gen replacement."""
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
from asset_factory.legacy_authored_chain import (FAMILIES,HISTORICAL,EXPECTED_SWITCH,
    require,marker,strict_log,verify_receipt,verify_chain,capture)
from asset_factory.legacy_authored_profile_probe import import_text,change_profile,profile_params,exact

HISTORICAL_PARAMS={
    "meshes/generate_lods":"true","meshes/ensure_tangents":"true",
    "meshes/create_shadow_meshes":"true","meshes/light_baking":"1",
    "meshes/force_disable_compression":"true","gltf/embedded_image_handling":"1",
    "gltf/texture_map_mode":"1","import_script/path":'""',
}

def compatibility_profile(text):
    base=import_text(text)
    require(profile_params(base)==HISTORICAL_PARAMS,"unrecognized historical profile")
    return change_profile(base,{"meshes/generate_lods":"false"})

def verify_compatibility_profile(path):
    require(profile_params(path.read_text())==HISTORICAL_PARAMS|{"meshes/generate_lods":"false"},
            "compatibility import parameters drift")

def fixture(w,name,bundled=False):
    text=(HERE/name).read_text()
    if bundled:
        old='load("res://asset.glb")'
        require(text.count(old)==1,"fixture source path drift: "+name)
        text=text.replace(old,'load("res://asset.scn")')
    (w/name).write_text(text)

def native_audit(args,w,a,bundled=False):
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        fixture(w,name,bundled)
    log=strict_log(run([args.godot,"--headless","--path",str(w),"--script","res://pbr_godot.gd",
        "--",str(a["materials"]),str(FAMILIES[args.family]),"--uv-clean","--normal-maps"],w,w/"pbr.log",90))
    require(f"APEX_UV_GODOT PASS {a['triangles']}" in log.splitlines()
            and "APEX_TANGENT_GODOT PASS" in log and "APEX_PBR_GODOT PASS" in log,"native PBR gate")
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(w),"--script","res://lod_uv_audit.gd"],
                   w,w/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(receipt,a["triangles"])
    return receipt

def visual_gate(comparisons):
    required={"historical_aa","editor_aa","bundled_aa","historical_editor","historical_bundled","editor_bundled"}
    require(set(comparisons)==required,"incomplete visual matrix")
    return all(exact(row) for row in comparisons.values())

def evaluate_level(args,source,w,level):
    pbr=w/"pbr"
    source_sha=digest(source/"staging/asset.glb")
    report=stage(source,source_sha,args.blender,args.godot,pbr,FAMILIES[args.family],False,True,True)
    require(report["status"]=="PASS","PBR stage failed: "+str(report.get("error")))
    a=report["asset"]
    triangles=a["triangles"]
    require(triangles==HISTORICAL[args.family].get(level,triangles),"historical triangle count drift")
    require(a["uv_degenerate_triangles"]==0 and a["normal_maps"]=="PASS","PBR regression")
    src=pbr/"staging/asset.glb"
    sha=a["sha256"]
    require(digest(src)==sha,"PBR hash mismatch")
    history=w/"historical"
    repeat=w/"historical-repeat"
    for folder in (history,repeat):
        capture_full_detail(pbr/"staging",folder,args.godot,sha)
    editor=w/"editor"
    editor.mkdir()
    shutil.copyfile(src,editor/"asset.glb")
    shutil.copyfile(history/"project.godot",editor/"project.godot")
    (editor/"asset.glb.import").write_text(compatibility_profile((history/"asset.glb.import").read_text()))
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(editor)],editor,editor/"import.log",120))
    verify_compatibility_profile(editor/"asset.glb.import")
    editor_receipt=native_audit(args,editor,a)
    first=capture(args,editor,"editor","a")
    second=capture(args,editor,"editor","b")

    # Do not serialize references to extracted .ctex cache files. Copy the
    # exact native image data to local ImageTexture objects before packing.
    # Then load in a genuinely new project with no GLB, PNG or import cache.
    isolated=w/"isolated"
    isolated.mkdir()
    shutil.copyfile(history/"project.godot",isolated/"project.godot")
    shutil.copyfile(HERE/"legacy_compat_bundle.gd",editor/"legacy_compat_bundle.gd")
    scene=isolated/"asset.scn"
    log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(editor),"--rendering-method","gl_compatibility",
        "--audio-driver","Dummy","--script","res://legacy_compat_bundle.gd","--",str(scene)],editor,editor/"bundle.log",120))
    require("APEX_COMPAT_BUNDLE PASS textures=" in log and scene.is_file() and scene.stat().st_size>0,"bundle receipt missing")
    bundle_sha=digest(scene)
    require(not (isolated/".godot").exists(),"isolated project not fresh")
    require({p.name for p in isolated.iterdir()}=={"asset.scn","project.godot"},"unexpected isolated dependencies")
    bundle_receipt=native_audit(args,isolated,a,True)
    require(editor_receipt==bundle_receipt,"persisted native mesh drift")
    b1=capture(args,isolated,"editor","a")
    b2=capture(args,isolated,"editor","b")
    comparisons={k:compare_pngs(x,y,960,540) for k,x,y in (
        ("historical_aa",history/"capture.png",repeat/"capture.png"),
        ("editor_aa",first,second),("bundled_aa",b1,b2),
        ("historical_editor",history/"capture.png",first),
        ("historical_bundled",history/"capture.png",b1),("editor_bundled",first,b1))}
    require(digest(src)==digest(editor/"asset.glb")==digest(history/"asset.glb")==digest(repeat/"asset.glb")==sha,"GLB source drift")
    require(digest(scene)==bundle_sha,"bundled scene changed")
    return {"level":level,"status":"PASS" if visual_gate(comparisons) else "FAIL",
            "triangles":triangles,"sha256":sha,"maps":a["maps"],"bundle_sha256":bundle_sha,
            "native":editor_receipt,"bundled_native":bundle_receipt,"visual":comparisons,
            "source_sha256":source_sha,"portable_raw_glb":"NOT_RUN","uv2_atlas":"NOT_RUN",
            "serialized_tangents":"NOT_RUN","promotion":"BLOCKED"}

def matrix(args):
    require(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==args.candidate_sha,
            "candidate checkout mismatch")
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace required")
    w.mkdir()
    result={"family":args.family,"candidate_sha":args.candidate_sha,"status":"FAIL","promotion":"BLOCKED",
            "scope":"legacy compatible editor and bundled scenes; historical reference unchanged",
            "historical_520_gate":"UNCHANGED_SEPARATE","authored_raw_glb_gate":"UNCHANGED_SEPARATE",
            "next_gen_16":"NOT_RUN","uv2_atlas":"NOT_RUN","baking":"NOT_RUN",
            "serialized_tangents":"NOT_RUN","physical_gpu":"NOT_RUN","levels":[]}
    try:
        source=w/"source"
        build=build_set(HERE/("demo_wheel_"+args.family+".json"),args.blender,args.godot,source,False)
        require(build["status"]=="PASS","procedural source chain: "+str(build.get("error")))
        result["procedural_source_chain"]={"identity":build["identity_contract"],"switch":build["switch_test"]}
        for level in range(3):
            loc=w/f"level{level}"
            loc.mkdir()
            try:
                row=evaluate_level(args,source/f"lod{level}",loc,level)
            except Exception as exc:
                row={"level":level,"status":"FAIL","error":str(exc)}
                logs=sorted(loc.rglob("*.log"),key=lambda x:x.stat().st_mtime)
                if logs:row["last_log_tail"]=logs[-1].read_text(errors="replace")[-2400:]
            result["levels"].append(row)
            print("APEX_COMPAT_LEVEL "+json.dumps({k:v for k,v in row.items() if k!="maps"}|{"family":args.family},sort_keys=True),flush=True)
        require(all("bundle_sha256" in x for x in result["levels"]),"incomplete compatibility chain")
        counts=[x["triangles"] for x in result["levels"]]
        verify_chain(counts,[x["sha256"] for x in result["levels"]],[x["maps"] for x in result["levels"]])
        require(len({x["bundle_sha256"] for x in result["levels"]})==3,"aliased scene levels")
        chain=w/"chain"
        chain.mkdir()
        shutil.copyfile(w/"level0/isolated/project.godot",chain/"project.godot")
        for i,row in enumerate(result["levels"]):
            dst=chain/f"lod{i}.scn"
            shutil.copyfile(w/f"level{i}/isolated/asset.scn",dst)
            require(digest(dst)==row["bundle_sha256"],"chain copy drift")
        switch=(HERE/"legacy_authored_switch.gd").read_text()
        require(switch.count('res://lod%d.glb')==1,"switch fixture path drift")
        (chain/"legacy_authored_switch.gd").write_text(switch.replace('res://lod%d.glb','res://lod%d.scn'))
        log=strict_log(run([args.godot,"--headless","--path",str(chain),"--script","res://legacy_authored_switch.gd",
            "--",*map(str,counts)],chain,chain/"switch.log",90))
        result["switch"]=marker(log,"APEX_LOD ")
        require(result["switch"]=={"status":"PASS","distances_m":DISTANCES,"levels":EXPECTED_SWITCH,"visible_roots":1},"switch mismatch")
        require(all(x["status"]=="PASS" for x in result["levels"]),"historical visual or persisted scene mismatch")
        result["status"]="PASS"
    except Exception as exc:
        result["error"]=str(exc)
    finally:
        (w/"compatibility-chain.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        print("APEX_COMPAT_CHAIN "+json.dumps({k:v for k,v in result.items() if k!="levels"}|
            {"levels":[{k:v for k,v in x.items() if k in ("level","status","triangles","error")} for x in result["levels"]]},sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=FAMILIES,required=True)
    for k in ("workspace","candidate-sha","blender","godot"):p.add_argument("--"+k,required=True)
    return matrix(p.parse_args())

if __name__=="__main__":sys.exit(main())
