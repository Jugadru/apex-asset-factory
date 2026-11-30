"""Locate residual pixels and test native index order with exact buffer controls."""
import json
from pathlib import Path
import shutil

from asset_factory.pixel_compare import _decode, compare_pngs
from asset_factory.atlas_capture import HERE, digest
from asset_factory.import_profile import precise_project, verify_precise_import
from asset_factory.secure_run import run
from asset_factory.validate_glb import require


def locate(a,b,width=960,height=540,limit=64):
    left,_=_decode(a,width,height);right,_=_decode(b,width,height)
    changes=[]
    for i in range(0,len(left),4):
        if left[i:i+4]!=right[i:i+4]:
            p=i//4
            changes.append({"x":p%width,"y":p//width,"reference":list(left[i:i+4]),"candidate":list(right[i:i+4])})
            if len(changes)>limit:
                raise ValueError("residual pixel budget exceeded; full visual regression")
    return changes


def instrument(script,restore):
    marker="    root.add_child(car)\n"
    require(script.count(marker)==1,"capture entrypoint drift")
    return script.replace(marker,marker+'''    root.mesh_lod_threshold = 0.0
    var ref := (load("res://reference.glb") as PackedScene).instantiate() as Node3D
    var audit := preload("res://native_index_order.gd").new()
    var ok := audit.apply(car,ref,'''+("true" if restore else "false")+''')
    ref.free()
    if not ok:
        printerr("APEX_INDEX_ORDER_FAIL ",audit.error)
        quit(21)
        return
    print("APEX_INDEX_ORDER ",JSON.stringify({"surfaces":audit.surfaces,"changed_surfaces":audit.changed_surfaces,"matched_triangles":audit.matched_triangles,"mismatched_attributes":audit.mismatched_attributes}))
''')


def capture(parent,reference,parent_sha,ref_sha,w,godot,restore):
    w.mkdir()
    for source,name,sha in ((parent,"asset.glb",parent_sha),(reference,"reference.glb",ref_sha)):
        require(digest(source/"asset.glb")==sha,"source changed")
        shutil.copyfile(source/"asset.glb",w/name)
        require(digest(w/name)==sha,"copy changed")
    (w/"project.godot").write_text(precise_project((parent/"project.godot").read_text()))
    (w/"staging.gd").write_text(instrument((parent/"staging.gd").read_text(),restore))
    shutil.copyfile(HERE/"native_index_order.gd",w/"native_index_order.gd")
    g=str(Path(godot).resolve(strict=True))
    log=run([g,"--headless","--path",str(w),"--editor","--import"],w,w/"import.log",120)
    require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"import error")
    verify_precise_import(w)
    cmd=(["xvfb-run","-a"] if shutil.which("xvfb-run") else [])+[g,"--path",str(w),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://staging.gd","--","--capture"]
    log=run(cmd,w,w/"capture.log",60)
    require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")),"capture error")
    lines=[x.removeprefix("APEX_INDEX_ORDER ") for x in log.splitlines() if x.startswith("APEX_INDEX_ORDER ")]
    require(len(lines)==1,"missing index receipt")
    receipt=json.loads(lines[0])
    require(receipt["matched_triangles"]>0,"empty mesh audit")
    require(digest(w/"asset.glb")==parent_sha and digest(w/"reference.glb")==ref_sha,"asset changed")
    return receipt


def diagnose(reference,candidate,ref_sha,cand_sha,ref_image,cand_image,w,godot):
    w.mkdir()
    result={"status":"FAIL","promotion":"BLOCKED","pixels":locate(ref_image,cand_image)}
    variants={}
    try:
        for label,parent,sha,restore in (("reference_control",reference,ref_sha,False),
                                         ("candidate_control",candidate,cand_sha,False),
                                         ("candidate_ordered",candidate,cand_sha,True)):
            first=w/label;repeat=w/(label+"-repeat")
            a=capture(parent,reference,sha,ref_sha,first,godot,restore)
            b=capture(parent,reference,sha,ref_sha,repeat,godot,restore)
            aa=compare_pngs(first/"capture.png",repeat/"capture.png",960,540)
            require(a==b and aa["pixel_identity"]=="PASS" and aa["png_sha256_equal"],"unstable index A/A")
            ab=compare_pngs(ref_image if label!="candidate_control" else cand_image,first/"capture.png",960,540)
            variants[label]=dict(a,aa=aa,ab=ab)
            if not restore:
                require(a["changed_surfaces"]==0 and ab["pixel_identity"]=="PASS" and ab["png_sha256_equal"],"index no-op control changed")
            else:
                variants[label]["remaining_pixels"]=locate(ref_image,first/"capture.png")
        result["status"]="DIAGNOSTIC_COMPLETE"
        result["ordered_visual_gate"]="PASS" if variants["candidate_ordered"]["ab"]["pixel_identity"]=="PASS" and variants["candidate_ordered"]["ab"]["png_sha256_equal"] else "FAIL"
    except Exception as exc:
        result["error"]=str(exc)
        for path in sorted(w.glob("*/capture.log")):
            print("--- "+str(path)+" ---\n"+path.read_text(errors="replace")[-10000:],flush=True)
    result["variants"]=variants
    (w/"diagnostic.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
