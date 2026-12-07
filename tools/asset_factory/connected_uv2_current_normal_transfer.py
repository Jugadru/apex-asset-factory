"""Gate normal transport, offline mips and lit base-level runtime diagnostics."""
import json
import shutil
import time
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run
from asset_factory.connected_uv2_current_baking import select_sources
from asset_factory.connected_uv2_current_detail_transfer import native
from asset_factory.connected_uv2_bake_fidelity import foreground_metrics
from asset_factory.pixel_compare import _decode
from asset_factory.connected_uv2_exact_mikk import build_library
from asset_factory.connected_uv2_godot_frame_audit import audit as godot_frame_audit

CHANNELS=("albedo","roughness","metallic","ao","normal")

def selected_normal(w,row):
    require(row["normal"]["status"]=="PASS","self normal not qualified")
    loc=w/f"current-baking/lod{row['level']}/normal"
    proxy=row["normal"]["normal_proxy"]
    path=loc/"baseline/a/normal-self.png" if proxy["status"]=="NOT_NEEDED" else loc/"index/candidate/a/normal-self.png"
    require(digest(path)==proxy["proxy_normal_png_sha256"],"selected normal source provenance")
    return path

def verify_maps(out,r):
    require(digest(out/"normal.png")==r["normal"]["sha256"],"normal PNG provenance")
    if r["status"]=="PASS":
        require(r["negative_z"]==0 and r["max_roundtrip_deg"]<=1.5 and r["padding"]["status"]=="PASS","normal acceptance")
        require(set(r["padding"]["channels"])==set(CHANNELS) and set(r["mipmaps"]["channels"])==set(CHANNELS),"texture pyramid channel coverage")
        for c in CHANNELS:
            require(digest(out/"padded"/(c+".png"))==r["padding"]["channels"][c]["sha256"],"padding PNG provenance")
            chain=r["mipmaps"]["channels"][c]
            require([m["level"] for m in chain]==list(range(1,12)),"mip level coverage")
            for m in chain:
                require(m["size"]==[2048>>m["level"]]*2 and digest(out/f"mip{m['level']}"/(c+".png"))==m["sha256"],"mip PNG provenance")

def lit(args,loc,editor,triangles,reference,cross,library):
    loc.mkdir()
    project=loc/"project";project.mkdir()
    for n in ("asset.glb","project.godot","asset.glb.import"):
        shutil.copyfile(editor/n,project/n)
    for n in ("connected_uv2_normal_sidecar.gd","connected_uv2_cross_lod_lit.gd"):
        shutil.copyfile(HERE/n,project/n)
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(project)],project,project/"import.log",120))
    hashes={str(p):digest(p) for p in reference+cross}
    captures={}
    for route,paths in (("self",reference),("cross",cross)):
        trials=[]
        for trial in ("a","b"):
            out=loc/(route+"-"+trial);out.mkdir()
            log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(project),"--rendering-method","gl_compatibility",
                "--audio-driver","Dummy","--script","res://connected_uv2_cross_lod_lit.gd","--",*map(str,paths),str(out)],
                project,project/(route+"-"+trial+".log"),120))
            r=marker(log,"APEX_CROSS_LOD_LIT ")
            require(r["status"]=="PASS" and r["triangles"]==triangles and r["views"]==3 and r["mip"]==0,"lit native receipt")
            images={f"v{v}-{m}":_decode(out/f"v{v}-{m}.png",960,540) for v in range(3) for m in ("mask","lit")}
            trials.append((r,images))
        require(trials[0]==trials[1],"lit A/A drift")
        captures[route]=trials[0][1]
    frame_audit=godot_frame_audit(loc/"self-a/frame-audit.json",library)
    metrics={}
    for v in range(3):
        key=f"v{v}-mask";mask=captures["self"][key]
        require(mask==captures["cross"][key],"lit silhouette drift")
        key=f"v{v}-lit"
        metrics[key]=foreground_metrics(captures["self"][key][0],captures["cross"][key][0],mask[0])
    require(hashes=={str(p):digest(p) for p in reference+cross} and digest(project/"asset.glb")==digest(editor/"asset.glb"),"lit input mutation")
    # Initial experimental acceptance on identical target geometry. Cross-LOD
    # detail can intentionally differ from self-bake, so report separately.
    return {"status":"PASS" if all(m["mae_rgb8"]<=8 and m["p95_max_rgb8"]<=32 for m in metrics.values()) else "FAIL",
            "metrics":metrics,"godot_frame_audit":frame_audit,"repeat":"PASS","mae_limit_rgb8":8,"p95_limit_rgb8":32,
            "scope":"three lit views, fixed geometry and lights, base mip only","production_promotion":"BLOCKED"}

def run_all(args,w,levels,pairs,baking,detail):
    require(detail["status"]=="PASS" and len(detail["transfers"])==2,"normal transfer requires full scalar coverage")
    sources={i:(editor,n,sha) for i,editor,n,sha in select_sources(args,w,levels,pairs)}
    root=w/"current-normal-transfer";root.mkdir()
    library=build_library(root)
    source_normal=selected_normal(w,baking["levels"][0])
    results=[]
    for level in (1,2):
        loc=root/f"transfer-0-{level}";loc.mkdir()
        source,_,sha=sources[0];target,n,target_sha=sources[level]
        scalar=w/f"current-detail-transfer/transfer-0-{level}/a/output"
        row={"level":level,"status":"FAIL","normal_transfer":"NOT_RUN","lit":"NOT_RUN"}
        try:
            receipts=[];elapsed=[]
            for trial in ("a","b"):
                start=time.monotonic()
                r=native(args,loc/trial,"connected_uv2_cross_lod_normal_blender.py",
                    (source/"asset.glb",target/"asset.glb",source_normal,scalar,library),"APEX_CROSS_LOD_NORMAL ")
                elapsed.append(round(time.monotonic()-start,3))
                require(r["source_target_hashes"]==[sha,target_sha] and r["normal_source_sha256"]==digest(source_normal)
                    and r["texels"]==detail["transfers"][level-1]["texels"],"normal provenance or coverage drift")
                verify_maps(loc/trial/"output",r);receipts.append(r)
            require(receipts[0]==receipts[1],"normal and mip A/A drift")
            row["normal_transfer"]=receipts[0]|{"repeat":"PASS","elapsed_seconds":elapsed}
            if receipts[0]["status"]=="PASS":
                base=w/f"current-baking/lod{level}/channels/a"
                reference=[base/(c+".png") for c in CHANNELS[:3]]+[
                    w/f"current-detail-transfer/ao-lod{level}/a/ao.png",selected_normal(w,baking["levels"][level])]
                cross=[loc/"a/output/padded"/(c+".png") for c in CHANNELS]
                row["lit"]=lit(args,loc/"lit",target,n,reference,cross,library)
                if row["lit"]["status"]=="PASS":row["status"]="PASS"
        except Exception as exc:
            logs=sorted(loc.rglob("*.log"),key=lambda x:x.stat().st_mtime)
            row["error"]=str(exc)
            row["last_log_tail"]=logs[-1].read_text(errors="replace")[-5000:] if logs else None
        (loc/"receipt.json").write_text(json.dumps(row,indent=2,allow_nan=False))
        print("APEX_CURRENT_NORMAL_PAIR "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
        results.append(row)
    return {"status":"PASS" if all(r["status"]=="PASS" for r in results) else "FAIL","pairs":results,
            "scope":"cross-LOD normals, offline no-mixing mip diagnostics, lit base-mip comparison",
            "runtime_mipmap_qualification":"NOT_RUN","promotion":"BLOCKED"}
