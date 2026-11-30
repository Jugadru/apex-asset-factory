"""Persist the experimentally restored order in a native Godot scene.

Preserve GLB source, validate binary buffers across fresh processes, then
capture the saved scene without any runtime correction or reference asset.
"""
import json
from pathlib import Path
import shutil

from asset_factory.atlas_capture import HERE,digest
from asset_factory.import_profile import precise_project,verify_precise_import
from asset_factory.secure_run import run
from asset_factory.pixel_compare import compare_pngs
from asset_factory.validate_glb import require


def render_script(source):
    marker='load("res://asset.glb")'
    require(source.count(marker)==1,"staging entrypoint changed")
    return source.replace(marker,'load("res://ordered.scn")')


def receipt(log,status):
    require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"native persistent order error")
    lines=[x.removeprefix("APEX_PERSIST_ORDER ") for x in log.splitlines() if x.startswith("APEX_PERSIST_ORDER ")]
    require(len(lines)==1,"missing persistent receipt")
    data=json.loads(lines[0])
    require(data["status"]==status and data["meshes"]>0,"invalid persistent receipt")
    return data


def persist(reference,candidate,ref_sha,cand_sha,baseline,w,godot,triangles):
    w.mkdir()
    g=str(Path(godot).resolve(strict=True))
    for parent,name,sha in ((reference,"reference.glb",ref_sha),(candidate,"asset.glb",cand_sha)):
        require(digest(parent/"asset.glb")==sha,"source hash")
        shutil.copyfile(parent/"asset.glb",w/name)
        require(digest(w/name)==sha,"copy hash")
    (w/"project.godot").write_text(precise_project((candidate/"project.godot").read_text()))
    for name in ("native_index_order.gd","persist_order.gd"):
        shutil.copyfile(HERE/name,w/name)
    log=run([g,"--headless","--path",str(w),"--editor","--import"],w,w/"import.log",120)
    require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"persistent source import error")
    verify_precise_import(w)
    log=run([g,"--headless","--path",str(w),"--script","res://persist_order.gd","--","save"],w,w/"save.log",120)
    saved=receipt(log,"SAVED")
    require(saved["triangles"]==triangles,"persisted triangle count drift")
    scene=w/"ordered.scn";fingerprint=w/"ordered-fingerprint.json"
    sha=digest(scene);fingerprint_sha=digest(fingerprint)
    require(digest(w/"asset.glb")==cand_sha and digest(w/"reference.glb")==ref_sha,"parent file changed")
    results=[]
    for label in ("first","repeat"):
        fresh=w/label;fresh.mkdir()
        # No source GLB, import cache or reference file in the reload project.
        for name in ("ordered.scn","ordered-fingerprint.json","project.godot","persist_order.gd","native_index_order.gd"):
            shutil.copyfile(w/name,fresh/name)
        (fresh/"staging.gd").write_text(render_script((candidate/"staging.gd").read_text()))
        shutil.copyfile(HERE/"atlas_capture.gd",fresh/"atlas_capture.gd")
        log=run([g,"--headless","--path",str(fresh),"--script","res://persist_order.gd","--","verify"],fresh,fresh/"verify.log",120)
        checked=receipt(log,"RELOAD_PASS")
        require(checked["meshes"]==saved["meshes"],"reloaded mesh coverage")
        cmd=(["xvfb-run","-a"] if shutil.which("xvfb-run") else [])+[g,"--path",str(fresh),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://atlas_capture.gd","--","--capture"]
        log=run(cmd,fresh,fresh/"capture.log",60)
        require("APEX_IMPORT " in log and not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"persistent render error")
        require(digest(fresh/"ordered.scn")==sha and digest(fresh/"ordered-fingerprint.json")==fingerprint_sha,"reloaded resource changed")
        results.append(fresh/"capture.png")
    aa=compare_pngs(*results,960,540)
    ab=compare_pngs(baseline,results[0],960,540)
    require(aa["pixel_identity"]=="PASS" and aa["png_sha256_equal"],"saved resource A/A unstable")
    require(digest(scene)==sha and digest(fingerprint)==fingerprint_sha,"saved resource changed")
    return {"status":"PASS" if ab["pixel_identity"]=="PASS" and ab["png_sha256_equal"] else "FAIL",
            "scope":"persistent native Godot scene, not standalone GLB parity",
            "sha256":sha,"bytes":scene.stat().st_size,"source_glb_sha256":cand_sha,
            "reference_glb_sha256":ref_sha,"fingerprint_sha256":fingerprint_sha,
            "saved":saved,"reload":"PASS","aa":aa,"ab":ab,"promotion":"BLOCKED"}
