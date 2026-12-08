"""Qualification of the index-only disposable candidate; no asset promotion."""
import json
import shutil
from collections import defaultdict
from asset_factory.authored_mesh_contract import unpack,rows
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log,verify_receipt,capture
from asset_factory.legacy_authored_profile_probe import exact
from asset_factory.legacy_compat_chain import verify_compatibility_profile
from asset_factory.connected_uv2_audit import compare_native
from asset_factory.pixel_compare import compare_pngs
from asset_factory.secure_run import run

def edge_inventory(faces):
    edges=defaultdict(list)
    for face in faces:
        require(len(face)==3 and len(set(face))==3,"degenerate topology face")
        for a,b in zip(face,face[1:]+face[:1]):
            edge=tuple(sorted((a,b)))
            edges[edge].append(1 if a==edge[0] else -1)
    return {k:tuple(sorted(v)) for k,v in edges.items()}

def conflicts(edges):
    return {k for k,v in edges.items() if len(v)==2 and v[0]==v[1]}

def compare_edges(before,after):
    require(set(before)==set(after) and all(len(before[k])==len(after[k]) for k in before),"undirected incidence drift")
    a,b=conflicts(before),conflicts(after)
    return {"edges":len(before),"boundary_edges":sum(len(v)==1 for v in before.values()),
            "nonmanifold_edges":sum(len(v)>2 for v in before.values()),
            "conflicts_before":len(a),"conflicts_after":len(b),
            "new_conflicts":len(b-a),"resolved_conflicts":len(a-b),
            "changed_nonmanifold_orientation":sum(len(before[k])>2 and before[k]!=after[k] for k in before),
            "new_conflict_examples":[list(k) for k in sorted(b-a)[:8]]}

def topology(source,candidate):
    da,ba=unpack(source.read_bytes())
    db,bb=unpack(candidate.read_bytes())
    require(da==db,"metadata drift")
    result=[]
    total=0
    for mi,m in enumerate(da["meshes"]):
        left=[];right=[]
        for p in m["primitives"]:
            pos=rows(da,ba,p["attributes"]["POSITION"],3)
            require(pos==rows(db,bb,p["attributes"]["POSITION"],3),"position drift")
            for buf,target in ((ba,left),(bb,right)):
                ids=[x[0] for x in rows(da,buf,p["indices"],1)]
                require(len(ids)%3==0,"triangle index count")
                target.extend(tuple(pos[j] for j in ids[i:i+3]) for i in range(0,len(ids),3))
        require([sorted(x) for x in left]==[sorted(x) for x in right],"unordered face drift")
        total+=len(left)
        result.append({"mesh":mi,**compare_edges(edge_inventory(left),edge_inventory(right))})
    new=sum(x["new_conflicts"] for x in result)
    ambiguous=sum(x["changed_nonmanifold_orientation"] for x in result)
    return {"status":"PASS" if new==ambiguous==0 else "FAIL","triangles":total,
            "new_conflicts":new,"changed_nonmanifold_orientation":ambiguous,
            "resolved_conflicts":sum(x["resolved_conflicts"] for x in result),
            "scope":"exact coincident local-position edges within each mesh; not a watertightness certification",
            "affected":[x for x in result if x["new_conflicts"] or x["resolved_conflicts"] or x["changed_nonmanifold_orientation"]]}

def qualify(args,w,source,corrected,editor,history,first,expected,labels,a,size,native,proof):
    require(proof["status"]=="PASS","index causal gate not passed")
    source_sha=proof["source_sha256"];candidate_sha=proof["candidate_sha256"]
    require(digest(source)==source_sha and digest(corrected)==candidate_sha,"qualified input hash mismatch")
    w.mkdir()
    topo=topology(source,corrected)
    require(topo["triangles"]==a["triangles"],"topology count")
    # Preserve topology results even if a native invocation fails later.
    (w/"topology.json").write_text(json.dumps(topo,indent=2,allow_nan=False))
    print("APEX_INDEX_TOPOLOGY "+json.dumps(topo,sort_keys=True),flush=True)
    copied=w/"asset.glb"
    shutil.copyfile(corrected,copied)
    shutil.copyfile(editor/"project.godot",w/"project.godot")
    shutil.copyfile(editor/"asset.glb.import",w/"asset.glb.import")
    verify_compatibility_profile(w/"asset.glb.import")
    bl_uv=w/"blender-uv.json"
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
        "--python",str(HERE/"pbr_blender.py"),"--",str(copied),str(a["materials"]),str(size),
        "--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(bl_uv)],w,w/"blender.log",180))
    require(all(s in log for s in ("APEX_PBR_BLENDER PASS","APEX_TANGENT_BLENDER PASS",f"APEX_UV2_BLENDER PASS {a['triangles']}")),"corrected Blender native audit")
    bl=compare_native(expected,json.loads(bl_uv.read_text()),labels,True)
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(w)],w,w/"import.log",120))
    verify_compatibility_profile(w/"asset.glb.import")
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        shutil.copyfile(HERE/name,w/name)
    gd_uv=w/"godot-uv.json"
    log=strict_log(run([args.godot,"--headless","--path",str(w),"--script","res://pbr_godot.gd","--",
        str(a["materials"]),str(size),"--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(gd_uv)],w,w/"pbr.log",90))
    require(all(s in log for s in ("APEX_PBR_GODOT PASS","APEX_TANGENT_GODOT PASS",f"APEX_UV2_GODOT PASS {a['triangles']}")),"corrected Godot native audit")
    gd=compare_native(expected,json.loads(gd_uv.read_text()),labels)
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(w),"--script","res://lod_uv_audit.gd"],w,w/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(receipt,a["triangles"])
    # Existing historical camera plus rear opposite and high side view.
    template=(HERE/"legacy_authored_capture.gd").read_text()
    old="Vector3(6, 4.5, -7)"
    require(template.count(old)==1,"camera source drift")
    original_script=editor/"legacy_authored_capture.gd"
    before=original_script.read_bytes()
    visuals={}
    try:
        for name,offset in (("historical",old),("opposite","Vector3(-6, 4.5, 7)"),("high-side","Vector3(7, 8, 1)")):
            script=template.replace(old,offset)
            original_script.write_text(script)
            (w/"legacy_authored_capture.gd").write_text(script)
            ref_a=capture(args,editor,"editor","index-"+name+"-a")
            ref_b=capture(args,editor,"editor","index-"+name+"-b")
            new_a=capture(args,w,"editor","index-"+name+"-a")
            new_b=capture(args,w,"editor","index-"+name+"-b")
            visuals[name]={k:compare_pngs(x,y,960,540) for k,x,y in (
                ("reference_aa",ref_a,ref_b),("candidate_aa",new_a,new_b),("reference_candidate",ref_a,new_a))}
            if name=="historical":
                visuals[name]["original_reference"]=compare_pngs(first,ref_a,960,540)
                visuals[name]["historical_candidate"]=compare_pngs(history/"capture.png",new_a,960,540)
    finally:
        original_script.write_bytes(before)
    visual_ok=all(exact(x) for v in visuals.values() for x in v.values())
    require(digest(source)==source_sha and digest(corrected)==digest(copied)==candidate_sha,"qualification mutated source")
    return {"status":"PASS" if topo["status"]==bl["status"]==gd["status"]=="PASS" and receipt==native and visual_ok else "FAIL",
        "topology":topo,"native_blender":bl,"native_godot":gd,"native_mesh_equal":receipt==native,
        "visual":visuals,"source_sha256":source_sha,"candidate_sha256":candidate_sha,
        "promotion":"BLOCKED","baked_normal_runtime":"NOT_RUN","persisted_corrected_scene":"NOT_RUN"}
