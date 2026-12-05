"""Isolated corrected steering vehicle copies through the existing connected atlas pipeline.

Original raw vehicle, PBR baseline and atlas files are read-only. This experiment
does not generate build receipts or grant promotion authority.
"""
import json
import shutil
import struct
from copy import deepcopy
from asset_factory.build import HERE,digest,read_request
from asset_factory.validate_glb import inspect,read_document
from asset_factory.authored_mesh_contract import rows
from asset_factory.material_factory import glb,generate
from asset_factory.uv_repair import repair
from asset_factory.legacy_authored_chain import require,strict_log,marker,capture,verify_receipt,FAMILIES
from asset_factory.legacy_compat_chain import compatibility_profile,verify_compatibility_profile
from asset_factory.legacy_authored_profile_probe import exact
from asset_factory.connected_uv2_audit import compare_native
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.connected_uv2_import import write_tangent_atlas
from asset_factory.atlas_draw_order import write_draw_order
from asset_factory.pixel_compare import compare_pngs
from asset_factory.secure_run import run

ATTRS=("POSITION","NORMAL","TEXCOORD_0")

def splice(source,component,output,budget):
    qa,doc,decoded=inspect(source,budget)
    cd,cb,_,_=read_document(component)
    nodes=[n for n in doc["nodes"] if n.get("name")=="Steering_Rim"]
    require(len(nodes)==1 and len(cd["nodes"])==1 and cd["nodes"][0].get("name")=="Steering_Rim",
            "steering splice identity")
    node=nodes[0];cn=cd["nodes"][0]
    for k,default in (("translation",[0,0,0]),("rotation",[0,0,0,1]),("scale",[1,1,1]),("matrix",None)):
        require(node.get(k,default)==cn.get(k,default),"steering transform drift")
    mi=node["mesh"]
    require(sum(n.get("mesh")==mi for n in doc["nodes"])==1,"shared steering mesh")
    orig=doc["meshes"][mi]["primitives"]
    corrected=cd["meshes"][cn["mesh"]]["primitives"]
    require(len(orig)==len(corrected)==1,"steering primitive count")
    cp=corrected[0];op=orig[0]
    require(doc["materials"][op["material"]]["name"]==cd["materials"][cp["material"]]["name"]=="carbon",
            "steering material drift")
    require(set(cp["attributes"])==set(ATTRS),"corrected raw attributes")
    oldpos=decoded[op["attributes"]["POSITION"]]
    newrows={k:rows(cd,cb,cp["attributes"][k],w) for k,w in zip(ATTRS,(3,3,2))}
    newids=rows(cd,cb,cp["indices"],1)
    require(set(oldpos)==set(newrows["POSITION"]) and len(newids)==len(decoded[op["indices"]])==708,
            "steering vertex set/triangle count drift")
    out=deepcopy(doc);out["accessors"]=[];out["bufferViews"]=[];data=bytearray()
    def put(values,ctype,kind,target):
        data.extend(b"\0"*((-len(data))%4));offset=len(data)
        fmt=struct.Struct("<"+{5126:"f",5123:"H",5125:"I"}[ctype]*len(values[0]))
        for v in values:data.extend(fmt.pack(*v))
        vi=len(out["bufferViews"]);out["bufferViews"].append(dict(buffer=0,byteOffset=offset,byteLength=len(data)-offset,target=target))
        a=dict(bufferView=vi,componentType=ctype,count=len(values),type=kind)
        if kind=="VEC3":a.update(min=[min(v[i] for v in values) for i in range(3)],max=[max(v[i] for v in values) for i in range(3)])
        i=len(out["accessors"]);out["accessors"].append(a);return i
    for m,(before,after) in enumerate(zip(doc["meshes"],out["meshes"])):
        for p,q in zip(before["primitives"],after["primitives"]):
            values=newrows if m==mi else {k:decoded[p["attributes"][k]] for k in ATTRS}
            ids=newids if m==mi else decoded[p["indices"]]
            q["attributes"]={k:put(values[k],5126,kind,34962) for k,kind in zip(ATTRS,("VEC3","VEC3","VEC2"))}
            q["indices"]=put(ids,5123 if len(values["POSITION"])<=65536 else 5125,"SCALAR",34963)
    out["buffers"][0]["byteLength"]=len(data)
    with output.open("xb") as f:f.write(glb(out,data))
    result,ad,ax=inspect(output,budget)
    require(result["triangles"]==qa["triangles"],"vehicle triangle drift")
    for k in ("asset","nodes","scenes","scene","materials"):
        require(doc[k]==ad[k],"vehicle metadata drift: "+k)
    unchanged=0
    for m,(before,after) in enumerate(zip(doc["meshes"],ad["meshes"])):
        for p,q in zip(before["primitives"],after["primitives"]):
            require(p["material"]==q["material"],"primitive material drift")
            if m==mi:continue
            require(decoded[p["indices"]]==ax[q["indices"]],"non-steering index drift")
            require(all(decoded[p["attributes"][k]]==ax[q["attributes"][k]] for k in ATTRS),"non-steering attribute drift")
            unchanged+=len(decoded[p["indices"]])//3
    require(unchanged==qa["triangles"]-236 and digest(source)==qa["sha256"],"splice completeness")
    return {"source_sha256":qa["sha256"],"copy_sha256":result["sha256"],"triangles":qa["triangles"],
            "unchanged_triangles":unchanged,"corrected_triangles":236,"metadata":"EXACT"}

def hidden_capture(args,editor,output,work,tag):
    # Reuse the exact camera/light and original full-vehicle bounds. Hide only
    # the selected component AFTER bounds were computed. Never modify GLB/import.
    script=(HERE/"legacy_authored_capture.gd").read_text()
    anchor='    if true:\n        var cam := Camera3D.new()'
    require(script.count(anchor)==1,"capture camera anchor drift")
    script=script.replace(anchor,'''    var steering := car.find_children("Steering_Rim", "MeshInstance3D", true, false)
    if steering.size() != 1:
        quit(6)
        return
    (steering[0] as MeshInstance3D).visible = false
    if true:
        var cam := Camera3D.new()''')
    gd=work/"hide-steering.gd"
    if gd.exists():require(gd.read_text()==script,"hidden capture script drift")
    else:gd.write_text(script)
    before=digest(editor/"asset.glb")
    log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(editor),
        "--rendering-method","gl_compatibility","--audio-driver","Dummy","--script",str(gd),
        "--","editor",str(output)],work,work/(tag+".log"),90))
    marker(log,"APEX_IMPORT ")
    require(output.is_file() and digest(editor/"asset.glb")==before,"hidden capture source drift")

def visual_localization(args,work,original,corrected):
    from asset_factory.pixel_compare import _decode
    loc=work/"visual-localization";loc.mkdir()
    images={}
    for name,path in (("original",original),("corrected",corrected)):
        images[name]=path
        for trial in ("a","b"):
            hidden=loc/(name+"-hidden-"+trial+".png")
            hidden_capture(args,path.parent,hidden,loc,name+"-hidden-"+trial)
            images[name+"-"+trial]=hidden
    controls={name:compare_pngs(images[name+"-a"],images[name+"-b"],960,540)
              for name in ("original","corrected")}
    require(all(exact(v) for v in controls.values()),"hidden visual A/A instability")
    before,after,old_hidden,new_hidden=(_decode(images[k],960,540)[0]
        for k in ("original","corrected","original-a","corrected-a"))
    changed=[];old_mask=set();new_mask=set();hidden_changed=[]
    for i in range(518400):
        p=4*i
        a,b,c,d=(v[p:p+4] for v in (before,after,old_hidden,new_hidden))
        if a!=b:changed.append(i)
        if a!=c:old_mask.add(i)
        if b!=d:new_mask.add(i)
        if c!=d:hidden_changed.append(i)
    mask=old_mask|new_mask
    outside=[i for i in changed if i not in mask]
    def coords(ids):return [[i%960,i//960] for i in ids]
    def bounds(ids):
        return [min(i%960 for i in ids),min(i//960 for i in ids),
                max(i%960 for i in ids),max(i//960 for i in ids)] if ids else None
    report={"status":"PASS" if not outside and not hidden_changed else "FAIL",
            "hidden_aa":controls,"hidden_original_corrected":compare_pngs(images["original-a"],images["corrected-a"],960,540),
            "changed_pixels":len(changed),"changed_bounds_xyxy":bounds(changed),
            "original_steering_contribution_pixels":len(old_mask),"corrected_steering_contribution_pixels":len(new_mask),
            "union_contribution_pixels":len(mask),"outside_contribution_pixels":len(outside),
            "outside_bounds_xyxy":bounds(outside),"hidden_changed_pixels":len(hidden_changed),
            "changed_coordinates":coords(changed) if len(changed)<=256 else None,
            "scope":"causal visibility ablation at the existing deterministic camera; strict original identity remains separate"}
    (loc/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("APEX_STEERING_VISUAL_LOCALIZATION "+json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    require(report["status"]=="PASS","visual differences outside steering contribution")
    return report

def qualify(args,original,component,work,level,original_capture):
    from asset_factory.legacy_connected_atlas import plan
    work.mkdir()
    budget=read_request(original.parent.parent/"request.json")["triangle_budget"]
    size=FAMILIES[args.family]
    raw=work/"corrected-raw.glb"
    result={"level":level,"status":"FAIL","promotion":"BLOCKED","baking":"NOT_RUN"}
    result["splice"]=splice(original,component,raw,budget)
    tris=result["splice"]["triangles"]
    repaired=work/"repaired.glb"
    result["uv0"]=repair(raw,repaired,digest(raw),budget)
    staging=work/"corrected-baseline";staging.mkdir()
    ref=staging/"asset.glb"
    a=generate(repaired,digest(repaired),ref,budget,size,True)
    require(a["triangles"]==tris and a["uv_degenerate_triangles"]==0 and a["normal_maps"]=="PASS","corrected PBR base")
    (staging/"project.godot").write_text('[application]\nconfig/name="APEX corrected copy"\n[display]\nwindow/size/viewport_width=960\nwindow/size/viewport_height=540\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    shutil.copyfile(HERE/"staging.gd",staging/"staging.gd")
    history=work/"historical";repeat=work/"historical-repeat"
    for h in (history,repeat):capture_full_detail(staging,h,args.godot,a["sha256"])
    atlas=work/"atlas";atlas.mkdir()
    target,expected,labels,structural=plan(args,atlas,repaired,budget)
    result["structural"]=structural
    require(structural["status"]=="PASS" and structural["coverage_improved"] and structural["chart_count_reduced"],
            "corrected full-vehicle atlas structural gate")
    pbr=atlas/"pbr.glb";enriched=generate(target,digest(target),pbr,budget,size,True,uv_atlas=True)
    require(enriched["maps"]==a["maps"] and enriched["triangles"]==tris and enriched["materials"]==a["materials"],
            "corrected atlas PBR drift")
    tangents=atlas/"with-tangents.glb"
    result["serialized_tangents"]=write_tangent_atlas(args.godot,ref,pbr,tangents,atlas/"prepack")
    require(result["serialized_tangents"]["parent_sha256"]==digest(pbr) and
            result["serialized_tangents"]["reference_sha256"]==digest(ref),"corrected tangent provenance")
    editor=work/"editor";editor.mkdir();candidate=editor/"asset.glb"
    write_draw_order(args.godot,history,tangents,candidate,atlas)
    candidate_sha=digest(candidate)
    bl=atlas/"blender-uv.json"
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
         "--python",str(HERE/"pbr_blender.py"),"--",str(candidate),str(a["materials"]),str(size),
         "--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(bl)],atlas,atlas/"blender.log",180))
    require(all(s in log for s in ("APEX_PBR_BLENDER PASS","APEX_TANGENT_BLENDER PASS",f"APEX_UV2_BLENDER PASS {tris}")),
            "corrected full-vehicle Blender gate")
    result["native_blender"]=compare_native(expected,json.loads(bl.read_text()),labels,True)
    shutil.copyfile(history/"project.godot",editor/"project.godot")
    (editor/"asset.glb.import").write_text(compatibility_profile((history/"asset.glb.import").read_text()))
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(editor)],editor,editor/"import.log",120))
    verify_compatibility_profile(editor/"asset.glb.import")
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        shutil.copyfile(HERE/name,editor/name)
    gd=atlas/"godot-uv.json"
    log=strict_log(run([args.godot,"--headless","--path",str(editor),"--script","res://pbr_godot.gd","--",
         str(a["materials"]),str(size),"--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(gd)],
         editor,editor/"pbr.log",90))
    require(all(s in log for s in ("APEX_PBR_GODOT PASS","APEX_TANGENT_GODOT PASS",f"APEX_UV2_GODOT PASS {tris}")),
            "corrected full-vehicle Godot gate")
    result["native_godot"]=compare_native(expected,json.loads(gd.read_text()),labels)
    result["native_mesh"]=marker(strict_log(run([args.godot,"--headless","--path",str(editor),"--script","res://lod_uv_audit.gd"],
                   editor,editor/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(result["native_mesh"],tris)
    first=capture(args,editor,"editor","a");second=capture(args,editor,"editor","b")
    result["visual"]={k:compare_pngs(x,y,960,540) for k,x,y in (
        ("corrected_base_aa",history/"capture.png",repeat/"capture.png"),
        ("corrected_atlas_aa",first,second),
        ("corrected_base_atlas",history/"capture.png",first),
        ("original_corrected",original_capture,first))}
    require(all(exact(result["visual"][k]) for k in ("corrected_base_aa","corrected_atlas_aa","corrected_base_atlas")),
            "corrected atlas exact visual gate")
    require(result["native_blender"]["status"]==result["native_godot"]["status"]=="PASS","corrected native atlas status")
    result["visual_localization"]=visual_localization(args,work,original_capture,first)
    require(result["visual_localization"]["changed_pixels"]==result["visual"]["original_corrected"]["changed_pixels"],"visual localization count drift")
    require(digest(original)==result["splice"]["source_sha256"] and digest(raw)==result["splice"]["copy_sha256"] and
            digest(candidate)==candidate_sha and digest(ref)==a["sha256"],"corrected copy hash drift")
    result.update(status="PASS",candidate_sha256=candidate_sha,
                  original_visual_equivalence="PASS" if exact(result["visual"]["original_corrected"]) else "DIFFERENT",
                  scope="full corrected vehicle copy; UV0, connected UV2, serialized UV0 tangents, native import; original visual difference measured, no promotion")
    (work/"receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
