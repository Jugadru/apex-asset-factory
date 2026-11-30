"""Native packed tangent transplantation; compare with byte-identical update controls."""
import json
from pathlib import Path
import shutil

from asset_factory.atlas_capture import digest, HERE
from asset_factory.import_profile import precise_project, verify_precise_import
from asset_factory.secure_run import run
from asset_factory.pixel_compare import compare_pngs
from asset_factory.validate_glb import require


def instrument(script,transplant):
    old="    root.add_child(car)\n"
    require(script.count(old)==1,"staging entry point drift")
    new=old+'''    root.mesh_lod_threshold = 0.0
    var reference := (load("res://reference.glb") as PackedScene).instantiate() as Node3D
    var transfer := preload("res://native_tangent_transfer.gd").new()
    var ok := transfer.rebuild(car,reference,'''+("true" if transplant else "false")+''')
    reference.free()
    if not ok:
        printerr("TANGENT_TRANSFER_FAIL ",transfer.error)
        quit(20)
        return
    print("APEX_TANGENT_TRANSFER ",JSON.stringify({"changed_rows":transfer.changed_rows,"max_delta":transfer.max_delta,"mapped_corners":transfer.mapped_corners,"verified_surfaces":transfer.verified_surfaces}))
'''
    return script.replace(old,new)


def capture(parent,reference,parent_sha,ref_sha,w,godot,transplant):
    w.mkdir()
    for src,name,expected in ((parent/"asset.glb","asset.glb",parent_sha),(reference/"asset.glb","reference.glb",ref_sha)):
        require(digest(src)==expected,"parent asset hash drift")
        shutil.copyfile(src,w/name)
        require(digest(w/name)==expected,"copy hash drift")
    (w/"project.godot").write_text(precise_project((parent/"project.godot").read_text()))
    (w/"staging.gd").write_text(instrument((parent/"staging.gd").read_text(),transplant))
    shutil.copyfile(HERE/"native_tangent_transfer.gd",w/"native_tangent_transfer.gd")
    g=str(Path(godot).resolve(strict=True))
    log=run([g,"--headless","--path",str(w),"--editor","--import"],w,w/"import.log",120)
    require(not any(s in log for s in ("ERROR:","SCRIPT ERROR","Parse Error:")),"tangent fixture import failed")
    verify_precise_import(w)
    cmd=(["xvfb-run","-a"] if shutil.which("xvfb-run") else [])+[g,"--path",str(w),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://staging.gd","--","--capture"]
    log=run(cmd,w,w/"capture.log",60)
    require(not any(s in log for s in ("ERROR:","SCRIPT ERROR","Parse Error:")),"tangent capture failed")
    lines=[x.removeprefix("APEX_TANGENT_TRANSFER ") for x in log.splitlines() if x.startswith("APEX_TANGENT_TRANSFER ")]
    require(len(lines)==1,"missing tangent receipt")
    require(digest(w/"asset.glb")==parent_sha and digest(w/"reference.glb")==ref_sha,"asset changed")
    receipt=json.loads(lines[0])
    require(receipt["verified_surfaces"]>0 and (receipt["mapped_corners"]>0 if transplant else receipt["changed_rows"]==0),"incomplete native transfer audit")
    return receipt


def diagnose(reference,candidate,ref_sha,cand_sha,ref_image,cand_image,root,godot):
    root.mkdir()
    reports={}
    images={}
    for label,parent,sha,transplant in (("reference_rebuilt",reference,ref_sha,False),
                                       ("candidate_rebuilt",candidate,cand_sha,False),
                                       ("candidate_transferred",candidate,cand_sha,True)):
        w=root/label;repeat=root/(label+"-repeat")
        r=capture(parent,reference,sha,ref_sha,w,godot,transplant)
        r2=capture(parent,reference,sha,ref_sha,repeat,godot,transplant)
        aa=compare_pngs(w/"capture.png",repeat/"capture.png",960,540)
        require(r==r2 and aa["pixel_identity"]=="PASS" and aa["png_sha256_equal"],"tangent experiment A/A unstable")
        reports[label]=dict(r,aa=aa)
        images[label]=w/"capture.png"
    a=compare_pngs(ref_image,images["reference_rebuilt"],960,540)
    b=compare_pngs(cand_image,images["candidate_rebuilt"],960,540)
    c=compare_pngs(ref_image,images["candidate_transferred"],960,540)
    d=compare_pngs(images["reference_rebuilt"],images["candidate_transferred"],960,540)
    controls=all(r["pixel_identity"]=="PASS" and r["png_sha256_equal"] for r in (a,b))
    return {"status":"DIAGNOSTIC_COMPLETE","controls":"PASS" if controls else "FAIL",
            "reference_rebuild_ab":a,"candidate_rebuild_ab":b,"transfer_ab":c,"rebuilt_transfer_ab":d,
            "variants":reports,"promotion":"BLOCKED","scope":"native packed tangent region only; no GLB tangent serialization"}
