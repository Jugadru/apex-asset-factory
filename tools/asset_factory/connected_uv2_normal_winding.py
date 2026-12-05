"""Controlled winding intervention on a disposable bake proxy, never the asset."""
import math
from pathlib import Path

def select_targets(audit):
    if audit["negative_z_pixels"]==0:
        return []
    if audit["examples_truncated"] or audit["localized"]!=audit["negative_z_pixels"] or audit["ambiguous"] or audit["unlocated"]:
        raise ValueError("incomplete defect ownership")
    targets=set()
    for row in audit["records"]:
        if len(row["owners"])!=1:
            raise ValueError("ambiguous defect")
        owner=row["owners"][0]
        if owner["face_normal_dot"] is None or owner["face_normal_dot"]>=0:
            raise ValueError("defect not explained by opposing face orientation")
        targets.add(owner["polygon"])
    return sorted(targets)

def rebuild(mesh,targets,uv0,uv2):
    import bpy
    from mathutils import Vector
    targets=set(targets)
    vertices=[tuple(v.co) for v in mesh.vertices]
    faces=[list(p.vertices) for p in mesh.polygons]
    if any(len(f)!=3 or len(set(f))!=3 for f in faces):
        raise ValueError("nontriangular or repeated face in probe")
    if not targets.issubset(range(len(faces))):
        raise ValueError("target outside mesh")
    original_normals=[tuple(n.vector) for n in mesh.corner_normals]
    for i in targets:
        p=mesh.polygons[i]
        a,b,c=[Vector(vertices[j]) for j in faces[i]]
        normal=(b-a).cross(c-a)
        if normal.length==0 or any(normal.normalized().dot(Vector(original_normals[j]))>=0 for j in p.loop_indices):
            raise ValueError("not all corners oppose face orientation")
        faces[i]=[faces[i][0],faces[i][2],faces[i][1]]
    result=bpy.data.meshes.new("APEX disposable winding control")
    result.from_pydata(vertices,[],faces)
    result.update()
    for mat in mesh.materials:
        result.materials.append(mat)
    for name in (uv0,uv2):
        result.uv_layers.new(name=name)
    desired=[None]*len(result.loops)
    for old,new in zip(mesh.polygons,result.polygons):
        if tuple(new.vertices)!=tuple(faces[old.index]):
            raise ValueError("unexpected reconstruction order")
        new.material_index=old.material_index
        new.use_smooth=old.use_smooth
        mapping={mesh.loops[i].vertex_index:i for i in old.loop_indices}
        for j in new.loop_indices:
            i=mapping[result.loops[j].vertex_index]
            desired[j]=original_normals[i]
            for name in (uv0,uv2):
                result.uv_layers[name].data[j].uv=mesh.uv_layers[name].data[i].uv
                if tuple(result.uv_layers[name].data[j].uv)!=tuple(mesh.uv_layers[name].data[i].uv):
                    raise ValueError("UV corner drift")
    if any(n is None for n in desired):
        raise ValueError("unmapped corner normal")
    result.normals_split_custom_set(desired)
    result.uv_layers.active=result.uv_layers[uv2]
    result.uv_layers[uv2].active_render=True
    result.update()
    result.calc_loop_triangles()
    if len(result.polygons)!=len(mesh.polygons) or len(result.loop_triangles)!=len(faces) or [tuple(v.co) for v in result.vertices]!=vertices:
        raise ValueError("geometry drift in disposable probe")
    delta=max(math.dist(tuple(n.vector),wanted) for n,wanted in zip(result.corner_normals,desired))
    return result,{"faces":len(faces),"reversed":sorted(targets),"corner_normal_max_delta":delta}

def run_probe(low,materials,uv0,uv2,output,interior,baseline,normal_bake,interior_mask):
    import bpy
    import numpy as np
    original=low.data
    targets=select_targets(baseline["hemisphere_audit"])
    if not targets:
        return {"status":"NOT_NEEDED","targets":[],"promotion":"BLOCKED"}
    outcomes={}
    for label,ids in (("rebuilt-control",[]),("winding-candidate",targets)):
        mesh,receipt=rebuild(original,ids,uv0,uv2)
        try:
            low.data=mesh
            bpy.context.view_layer.update()
            mask=interior_mask(mesh,uv2)
            if not np.array_equal(mask,interior):
                raise ValueError("independent atlas mask drift")
            folder=Path(output)/label
            folder.mkdir()
            normal=normal_bake(materials,uv2,folder,mask,False,mesh)
            outcomes[label]={"reconstruction":receipt,"normal":normal}
        finally:
            low.data=original
            bpy.context.view_layer.update()
            bpy.data.meshes.remove(mesh)
    ctrl=outcomes["rebuilt-control"]["normal"]
    cand=outcomes["winding-candidate"]["normal"]
    control_exact=ctrl["raw_sha256"]==baseline["raw_sha256"] and ctrl["png_sha256"]==baseline["png_sha256"]
    # A reconstruction-only drift makes a causal claim inconclusive.
    result="INCONCLUSIVE" if not control_exact else ("PASS" if cand["negative_z_pixels"]==0 else "FAIL")
    return {"status":result,"targets":targets,"control_exact":control_exact,
            "baseline_negative_z_pixels":baseline["negative_z_pixels"],
            "candidate_negative_z_pixels":cand["negative_z_pixels"],"outcomes":outcomes,
            "scope":"disposable proxy only; original topology and material not modified",
            "promotion":"BLOCKED"}
