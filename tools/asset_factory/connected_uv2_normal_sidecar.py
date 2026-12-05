"""Native normal-direction diagnostics using the unchanged runtime GLB."""
import shutil
import json
from collections import Counter
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.connected_uv2_bake_fidelity import foreground_metrics
from asset_factory.pixel_compare import _decode
from asset_factory.secure_run import run

VIEWS=range(3)
MODES=("mask","flat","base","mip","rgb-base","rgb-mip")

def assess(runs):
    ref=runs["reference"]
    result={}
    for v in VIEWS:
        mask=ref[f"v{v}-mask"]
        for route in ("calibration","baseline","proxy"):
            other=runs[route]
            require(other[f"v{v}-mask"]==mask,"normal runtime mask drift")
            require(other[f"v{v}-flat"]==ref[f"v{v}-flat"],"flat normal control drift")
        for mode in ("base","mip","rgb-base","rgb-mip"):
            key=f"v{v}-{mode}"
            result[key]={route:foreground_metrics(ref[key][0],runs[route][key][0],mask[0]) for route in ("baseline","proxy")}
    return result

def calibration_details(reference,other,mask,width=960):
    require(len(reference)==len(other)==len(mask)>0 and len(mask)%4==0,"calibration RGBA coverage")
    hist=Counter()
    samples=[]
    outside=0
    for i in range(0,len(mask),4):
        delta=max(abs(reference[i+j]-other[i+j]) for j in range(3))
        if min(mask[i:i+3])<250:
            outside+=delta>0
            continue
        hist[delta]+=1
        if delta and len(samples)<16:
            pixel=i//4
            samples.append({"xy":[pixel%width,pixel//width],"reference":list(reference[i:i+3]),
                            "actual":list(other[i:i+3]),"max_delta":delta})
    return foreground_metrics(reference,other,mask)|{"histogram":dict(sorted(hist.items())),
        "changed_outside_foreground":outside,"examples_top_left":samples}

def measure(args,w,editor,baseline_dir,index_dir,proof,proxy,triangles):
    source=editor/"asset.glb"
    baseline=baseline_dir/"a"/"normal-self.png"
    corrected=index_dir/"candidate"/"a"/"normal-self.png"
    require(digest(source)==proof["source_sha256"],"original GLB provenance")
    if proof["status"]=="NOT_NEEDED":
        require(proxy["status"]=="NOT_NEEDED" and proxy["negative_after"]==0
                and proxy["repeat"]=="PASS","clean normal prerequisite")
        corrected=baseline
    else:
        require(proof["status"]==proxy["status"]=="PASS","normal proxy prerequisite")
    require(digest(corrected)==proxy["proxy_normal_png_sha256"],"selected normal PNG provenance")
    hashes={str(p):digest(p) for p in (source,baseline,corrected)}
    w.mkdir()
    project=w/"project"
    project.mkdir()
    for name in ("asset.glb","project.godot","asset.glb.import"):
        shutil.copyfile(editor/name,project/name)
    require(digest(project/"asset.glb")==hashes[str(source)],"runtime copied GLB mismatch")
    script="connected_uv2_normal_sidecar.gd"
    shutil.copyfile(HERE/script,project/script)
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(project)],project,project/"import.log",120))
    from asset_factory.legacy_compat_chain import verify_compatibility_profile
    verify_compatibility_profile(project/"asset.glb.import")
    results={};receipts={};surfaces=None
    for route,path in (("reference",baseline),("decoded-calibration",baseline),("calibration",baseline),("baseline",baseline),("proxy",corrected)):
        trials=[]
        for trial in ("a","b"):
            out=w/(route+"-"+trial)
            out.mkdir()
            log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(project),
                "--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://"+script,
                "--",route,str(path),str(out)],project,project/(route+"-"+trial+".log"),120))
            r=marker(log,"APEX_NORMAL_SIDECAR ")
            require(r["route"]==route and r["triangles"]==triangles and r["views"]==3 and r["modes"]==6 and r["surfaces"]>0 and r["mesh_unchanged"] is True,"invalid native normal receipt")
            if surfaces is None:surfaces=r["surfaces"]
            require(r["surfaces"]==surfaces,"surface count drift")
            captures={f"v{v}-{m}":_decode(out/f"v{v}-{m}.png",960,540) for v in VIEWS for m in MODES}
            trials.append((r,captures))
        require(trials[0]==trials[1],"native normal diagnostic A/A drift "+route)
        receipts[route],results[route]=trials[0]
    require(receipts["baseline"]|{"route":"proxy"}==receipts["proxy"],"tangent route drift")
    if proof["status"]=="NOT_NEEDED":
        require(results["baseline"]==results["proxy"],"clean route identical-map control drift")
    metrics=assess(results)
    controls={}
    for route in ("decoded-calibration","calibration"):
        controls[route]={key:calibration_details(results["reference"][key][0],results[route][key][0],
            results["reference"][key.split("-")[0]+"-mask"][0]) for key in metrics}
    calibration=controls["calibration"]
    calibration_exact=all(x["max_rgb8"]==0 for x in calibration.values())
    diagnostic={"status":"PASS" if calibration_exact else "FAIL","controls":controls,
                "source_sha256":hashes[str(source)],"triangles":triangles,
                "native_receipts":receipts,"promotion":"BLOCKED"}
    (w/"calibration.json").write_text(json.dumps(diagnostic,indent=2,allow_nan=False))
    print("APEX_SIDECAR_CALIBRATION "+json.dumps(diagnostic,sort_keys=True,allow_nan=False),flush=True)
    require(calibration_exact,"UV0 packed sidecar shader calibration differs from native tangent path")
    require(hashes=={str(p):digest(p) for p in (source,baseline,corrected)} and digest(project/"asset.glb")==hashes[str(source)],"normal diagnostic source mutation")
    return {"status":"MEASURED","repeat":"PASS","mask_and_flat":"PASS","triangles":triangles,
        "calibration":"PASS","calibration_metrics":calibration,"geometry":"EXACT_ORIGINAL",
        "calibration_route":"PACKED_NATIVE_UNORM16","decoded_calibration_exact":all(x["max_rgb8"]==0 for x in controls["decoded-calibration"].values()),
        "texture_route":"ORIGINAL_BAKE" if proof["status"]=="NOT_NEEDED" else "OFFLINE_PROXY",
        "native_receipts":receipts,"metrics":metrics,"runtime_normal_fidelity":"NOT_QUALIFIED",
        "scope":"UV0 reference uses Godot RG decode; baked UV2 measured with RG decode and signed RGB decode separately; not lit PBR",
        "promotion":"BLOCKED"}
