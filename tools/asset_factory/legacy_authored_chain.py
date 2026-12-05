"""Independent authored-style experiment. No replacement of legacy or Next-Gen gates."""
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

FAMILIES={"2012":256,"gt":512,"endurance":256}
HISTORICAL={"2012":{0:11804,1:6844,2:4252},"gt":{0:15080,2:4904},"endurance":{0:15116}}
EXPECTED_SWITCH=[0,0,1,1,2,2,1,1,0,2,0]
PROFILE=ROOT/"next_gen/godot"

def require(ok,message):
    if not ok:raise ValueError(message)

def marker(log,prefix):
    lines=[x[len(prefix):] for x in log.splitlines() if x.startswith(prefix)]
    require(len(lines)==1,"missing/duplicate receipt: "+prefix)
    return json.loads(lines[0])

def strict_log(log):
    require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"native log error")
    return log

def verify_profile(path):
    lines=path.read_text().splitlines()
    for key,value in (("meshes/generate_lods","false"),("meshes/force_disable_compression","true"),
                      ("meshes/ensure_tangents","false"),("meshes/create_shadow_meshes","false"),
                      ("import_script/path",'"res://preserve_authored_mesh.gd"')):
        require([x.split("=",1)[1] for x in lines if x.startswith(key+"=")]==[value],"authored import profile drift: "+key)

def verify_receipt(row,triangles):
    require(row.get("triangles")==triangles,"native triangle drift")
    require(row.get("lod_levels")==0,"unexpected automatic LOD")
    require(row.get("base_uv0_degenerate")==0 and row.get("lod_uv0_degenerate")==0,"native UV degeneration")

def verify_chain(counts,hashes,maps):
    require(len(counts)==len(hashes)==len(maps)==3,"incomplete procedural chain")
    require(all(type(x) is int and x>0 for x in counts) and counts[0]>counts[1]>counts[2],"nondecreasing triangle count")
    require(counts[1]<=.90*counts[0] and counts[2]<=.75*counts[0],"historical reduction policy")
    require(len(set(hashes))==3,"aliased GLB levels")
    require(bool(maps[0]) and maps[0]==maps[1]==maps[2],"PBR map drift")

def import_scene(args,w,files):
    w.mkdir()
    for name,path in files.items():
        shutil.copyfile(path,w/name)
        require(digest(path)==digest(w/name),"GLB copy drift")
        shutil.copyfile(PROFILE/"import-profile.txt",w/(name+".import"))
    shutil.copyfile(HERE/"legacy_gltf_loader.gd",w/"legacy_gltf_loader.gd")
    shutil.copyfile(HERE/"legacy_mesh_import.gd",w/"preserve_authored_mesh.gd")
    (w/"project.godot").write_text('[application]\nconfig/name="APEX Legacy Authored Chain"\n[display]\nwindow/size/viewport_width=960\nwindow/size/viewport_height=540\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(w)],w,w/"import.log",120))
    for name,path in files.items():
        verify_profile(w/(name+".import"))
        require(digest(path)==digest(w/name),"authored source mutated")

def capture(args,w,mode,trial):
    png=w/(mode+"-"+trial+".png")
    cmd=["xvfb-run","-a",args.godot,"--path",str(w),"--rendering-method","gl_compatibility",
         "--audio-driver","Dummy","--script","res://legacy_authored_capture.gd","--",mode,str(png)]
    log=strict_log(run(cmd,w,w/(mode+"-"+trial+".log"),90))
    marker(log,"APEX_IMPORT ")
    require(png.is_file(),"capture missing")
    return png

def evaluate_level(args,source,w,level):
    pbr=w/"pbr"
    source_sha=digest(source/"staging/asset.glb")
    report=stage(source,source_sha,args.blender,args.godot,pbr,FAMILIES[args.family],False,True,True)
    require(report["status"]=="PASS","PBR stage failed: "+str(report.get("error")))
    a=report["asset"];triangles=a["triangles"]
    require(triangles==HISTORICAL[args.family].get(level,triangles),"historical triangle count drift")
    require(a["uv_degenerate_triangles"]==0 and a["normal_maps"]=="PASS","PBR regression")
    src=pbr/"staging/asset.glb"
    require(digest(src)==a["sha256"],"PBR receipt mismatch")
    historical=w/"historical-full"
    capture_full_detail(pbr/"staging",historical,args.godot,a["sha256"])
    from asset_factory.connected_uv2_import import write_tangent_atlas
    from asset_factory.atlas_draw_order import write_draw_order
    tangents = w/"with-tangents.glb"
    write_tangent_atlas(args.godot,src,src,tangents,w/"prepack")
    authored = w/"draw-ordered.glb"
    write_draw_order(args.godot,historical,tangents,authored,w,isolate_faces=False)
    authored_sha = digest(authored)
    native=w/"authored"
    import_scene(args,native,{"asset.glb":authored})
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        shutil.copyfile(HERE/name,native/name)
    (native/"legacy_authored_capture.gd").rename(native/"authored_camera.gd")
    shutil.copyfile(HERE/"legacy_mipped_capture.gd",native/"legacy_authored_capture.gd")
    log=strict_log(run([args.godot,"--headless","--path",str(native),"--script","res://pbr_godot.gd",
                       "--",str(a["materials"]),str(FAMILIES[args.family]),"--uv-clean","--normal-maps"],
                       native,native/"pbr.log",90))
    require(f"APEX_UV_GODOT PASS {triangles}" in log.splitlines() and "APEX_TANGENT_GODOT PASS" in log
            and "APEX_PBR_GODOT PASS" in log,"native PBR gate")
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(native),
                         "--script","res://lod_uv_audit.gd"],native,native/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(receipt,triangles)
    pngs={mode+trial:capture(args,native,mode,trial) for mode in ("portable","editor") for trial in ("a","b")}
    pngs["historical"]=historical/"capture.png"
    comparisons={}
    for x,y in (("portablea","portableb"),("editora","editorb"),("portablea","editora"),("historical","editora")):
        comparisons[x+"__"+y]=compare_pngs(pngs[x],pngs[y],960,540)
    require(digest(src)==a["sha256"] and digest(native/"asset.glb")==authored_sha,"PBR GLB changed")
    visual=all(x["pixel_identity"]=="PASS" and x["png_sha256_equal"] for x in comparisons.values())
    diagnostic={"status":"NOT_RUN","promotion":"BLOCKED"}
    if level==0 and not visual:
        try:
            from asset_factory.legacy_authored_profile_probe import diagnose
            diagnostic=diagnose(args,w,src,historical,native,PROFILE,pngs["editora"],capture)
        except Exception as exc:
            diagnostic={"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
        print("APEX_AUTHORED_PROFILE "+json.dumps({"family":args.family,**diagnostic},sort_keys=True),flush=True)
    return {"level":level,"status":"PASS" if visual else "FAIL","triangles":triangles,
            "sha256":authored_sha,"parent_sha256":a["sha256"],"maps":a["maps"],"native":receipt,"visual":comparisons,
            "source_sha256":source_sha,"serialized_tangents":"PASS","uv2_atlas":"NOT_RUN",
            "profile_isolation":diagnostic}

def matrix(args):
    require(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==args.candidate_sha,
            "candidate checkout mismatch")
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace required")
    w.mkdir()
    result={"family":args.family,"candidate_sha":args.candidate_sha,"status":"FAIL","promotion":"BLOCKED",
            "profile":"three procedural source levels, authored import experiment",
            "historical_520_gate":"UNCHANGED_SEPARATE","next_gen_16":"NOT_RUN","uv2_atlas":"NOT_RUN",
            "baking":"NOT_RUN","serialized_tangents":"NOT_RUN","physical_gpu":"NOT_RUN","levels":[]}
    try:
        request=HERE/("demo_wheel_"+args.family+".json")
        source=w/"source"
        build=build_set(request,args.blender,args.godot,source,False)
        require(build["status"]=="PASS","procedural source chain: "+str(build.get("error")))
        result["procedural_source_chain"]={"status":build["status"],"switch":build["switch_test"],"identity":build["identity_contract"]}
        for level in range(3):
            loc=w/("level"+str(level));loc.mkdir()
            try:
                row=evaluate_level(args,source/("lod"+str(level)),loc,level)
            except Exception as exc:
                row={"level":level,"status":"FAIL","error":str(exc)}
                logs=sorted(loc.rglob("*.log"),key=lambda x:x.stat().st_mtime)
                if logs:row["last_log_tail"]=logs[-1].read_text(errors="replace")[-1800:]
            result["levels"].append(row)
            print("APEX_AUTHORED_LEVEL "+json.dumps({k:v for k,v in row.items() if k!="maps"}|{"family":args.family},sort_keys=True),flush=True)
        require(all("sha256" in row for row in result["levels"]),"incomplete native chain")
        counts=[row["triangles"] for row in result["levels"]]
        verify_chain(counts,[row["sha256"] for row in result["levels"]],[row["maps"] for row in result["levels"]])
        chain=w/"chain"
        import_scene(args,chain,{f"lod{i}.glb":w/f"level{i}/draw-ordered.glb" for i in range(3)})
        shutil.copyfile(HERE/"legacy_authored_switch.gd",chain/"legacy_authored_switch.gd")
        log=strict_log(run([args.godot,"--headless","--path",str(chain),"--script","res://legacy_authored_switch.gd",
                           "--",*map(str,counts)],chain,chain/"switch.log",90))
        expected={"status":"PASS","distances_m":DISTANCES,"levels":EXPECTED_SWITCH,"visible_roots":1}
        result["switch"]=marker(log,"APEX_LOD ")
        require(result["switch"]==expected,"authored switch mismatch")
        require(all(row["status"]=="PASS" for row in result["levels"]),"matched-level exact visual gate failed")
        result["status"]="PASS"
    except Exception as exc:
        result["error"]=str(exc)
    finally:
        (w/"authored-chain.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        print("APEX_AUTHORED_CHAIN "+json.dumps({k:v for k,v in result.items() if k!="levels"}|
              {"levels":[{k:v for k,v in row.items() if k in ("level","status","triangles","error")} for row in result["levels"]]},sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=FAMILIES,required=True)
    for k in ("workspace","candidate-sha","blender","godot"):p.add_argument("--"+k,required=True)
    return matrix(p.parse_args())

if __name__=="__main__":sys.exit(main())
