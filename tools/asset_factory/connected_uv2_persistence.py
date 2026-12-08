"""Read-only native persistence gate for a validated connected UV2 candidate."""
import json
import shutil
from asset_factory.build import HERE,digest
from asset_factory.secure_run import run
from asset_factory.legacy_authored_chain import require,strict_log,marker,capture,verify_receipt
from asset_factory.legacy_compat_chain import fixture
from asset_factory.legacy_authored_profile_probe import exact
from asset_factory.connected_uv2_audit import compare_native
from asset_factory.pixel_compare import compare_pngs


def fingerprint_gate(before,after,before_sha,after_sha):
    require(isinstance(before,dict) and isinstance(after,dict)
            and bool(before.get("meshes")) and type(before.get("unique_textures")) is int
            and before["unique_textures"]>0,"empty resource fingerprint")
    require(before==after and before_sha==after_sha,"persisted resource fingerprint drift")


def graphical(args,w,script,tail,tag):
    return strict_log(run(["xvfb-run","-a",args.godot,"--path",str(w),
        "--rendering-method","gl_compatibility","--audio-driver","Dummy",
        "--script","res://"+script,"--",*tail],w,w/(tag+".log"),120))


def fingerprint(args,w,scene):
    name="connected_uv2_fingerprint.gd"
    shutil.copyfile(HERE/name,w/name)
    out=w/"atlas-fingerprint.json"
    require(not out.exists(),"fingerprint path already exists")
    receipt=marker(graphical(args,w,name,[scene,str(out)],"atlas-fingerprint"),
                   "APEX_COMPAT_FINGERPRINT ")
    data=json.loads(out.read_text())
    require(receipt["meshes"]==len(data["meshes"])>0
            and receipt["textures"]==data["unique_textures"]>0,"fingerprint coverage")
    return data,digest(out)


def persist_atlas(args,w,editor,history,reference_png,expected,labels,a,size,native,
                  editor_png,candidate_sha):
    require(digest(editor/"asset.glb")==candidate_sha,"candidate hash drift before persistence")
    before,before_sha=fingerprint(args,editor,"asset.glb")
    isolated=w/"isolated-atlas"
    isolated.mkdir()
    shutil.copyfile(history/"project.godot",isolated/"project.godot")
    scene=isolated/"asset.scn"
    shutil.copyfile(HERE/"legacy_compat_bundle.gd",editor/"legacy_compat_bundle.gd")
    log=graphical(args,editor,"legacy_compat_bundle.gd",[str(scene)],"atlas-bundle")
    require("APEX_COMPAT_BUNDLE PASS textures=" in log and scene.is_file()
            and scene.stat().st_size>0,"atlas bundle failed")
    sha=digest(scene)
    require({p.name for p in isolated.iterdir()}=={"asset.scn","project.godot"},
            "isolated atlas has external inputs")
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        fixture(isolated,name,True)
    out=isolated/"reloaded-uv.json"
    log=strict_log(run([args.godot,"--headless","--path",str(isolated),"--script",
        "res://pbr_godot.gd","--",str(a["materials"]),str(size),"--uv-clean",
        "--normal-maps","--uv-atlas","--uv-audit-output",str(out)],isolated,isolated/"pbr.log",90))
    require(all(x in log for x in ("APEX_PBR_GODOT PASS","APEX_TANGENT_GODOT PASS",
        f"APEX_UV2_GODOT PASS {a['triangles']}")),"persisted PBR/UV2/tangent audit")
    uv=compare_native(expected,json.loads(out.read_text()),labels)
    require(uv["status"]=="PASS","persisted UV2 structural gate")
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(isolated),
        "--script","res://lod_uv_audit.gd"],isolated,isolated/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(receipt,a["triangles"])
    require(receipt==native,"persisted mesh receipt drift")
    after,after_sha=fingerprint(args,isolated,"asset.scn")
    fingerprint_gate(before,after,before_sha,after_sha)
    first=capture(args,isolated,"editor","a")
    second=capture(args,isolated,"editor","b")
    visual={k:compare_pngs(x,y,960,540) for k,x,y in (
        ("bundle_aa",first,second),("historical_bundle",reference_png,first),
        ("editor_bundle",editor_png,first))}
    require(all(exact(v) for v in visual.values()),"persisted atlas visual drift")
    require(digest(scene)==sha and digest(editor/"asset.glb")==candidate_sha,"persistence mutated input")
    return {"status":"PASS","bundle_sha256":sha,"bundle_bytes":scene.stat().st_size,
            "candidate_sha256":candidate_sha,"resource_fingerprint_sha256":before_sha,
            "native_uv":uv,"native_mesh":receipt,"visual":visual,
            "external_dependencies":0,"promotion":"BLOCKED","baking":"NOT_RUN"}
