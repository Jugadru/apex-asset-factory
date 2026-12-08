"""Read-only pre-export signatures and explicit deterministic triangulation trial.

Runs the original generator via in-memory hooks. No original file is modified.
Only bevel-box mesh copies are triangulated. Their exact positions, corner UVs
and authored normals are explicitly carried to the candidate.
"""
import hashlib
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent

def sha(value):
    return hashlib.sha256(json.dumps(value,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def cycle(items):
    items=tuple(items)
    return min(items[i:]+items[:i] for i in range(len(items)))

def signature(mesh):
    mesh.calc_loop_triangles()
    uv=mesh.uv_layers.active
    def corner(i):
        l=mesh.loops[i]
        return (tuple(mesh.vertices[l.vertex_index].co),tuple(mesh.corner_normals[i].vector),
                tuple(uv.data[i].uv) if uv else None)
    polygons=[cycle(tuple(corner(i) for i in p.loop_indices)) for p in mesh.polygons]
    triangles=[cycle(tuple(corner(i) for i in t.loops)) for t in mesh.loop_triangles]
    return {"positions":sha(sorted(tuple(v.co) for v in mesh.vertices)),
            "polygons":sha(sorted(polygons)),"triangles":sha(sorted(triangles)),
            "ordered_triangles":sha(triangles),"vertices":len(mesh.vertices),
            "polygon_count":len(polygons),"triangle_count":len(triangles)}

STAGES={}
def record(name,stage,mesh):
    STAGES.setdefault(name,{})[stage]=signature(mesh)

def explicit_copy(ob):
    original=ob.data
    original.calc_loop_triangles()
    uv=original.uv_layers.active
    if uv is None:raise ValueError("missing box UV")
    ps=[tuple(v.co) for v in original.vertices]
    faces=[];corners=[];materials=[];smooth=[];policies=[]
    for p in original.polygons:
        loops=list(p.loop_indices)
        # A deterministic cyclic origin based on exact coordinates; for a
        # planar convex quad select a stable diagonal. Nonplanar polygons
        # retain Blender's evaluated triangulation, never flatten the surface.
        if len(loops)==4:
            k=min(range(4),key=lambda j:ps[original.loops[loops[j]].vertex_index])
            ordered=loops[k:]+loops[:k]
            a,b,c,d=(Vector(ps[original.loops[i].vertex_index]) for i in ordered)
            gn=(b-a).cross(c-a)
            scale=max((b-a).length,(c-a).length,(d-a).length)
            # Exact coplanarity in float32 vector arithmetic; fail closed
            # to native loop triangulation if the surface is nonplanar.
            planar=gn.length>0 and float(gn.dot(d-a))==0.
            convex=planar and all(float((v-u).cross(w-v).dot(gn))>0
                for u,v,w in ((a,b,c),(b,c,d),(c,d,a),(d,a,b)))
            if convex:
                tris=[(ordered[0],ordered[1],ordered[2]),(ordered[0],ordered[2],ordered[3])]
                policies.append("EXPLICIT_PLANAR_QUAD")
            else:
                tris=[tuple(t.loops) for t in original.loop_triangles if t.polygon_index==p.index]
                policies.append("NATIVE_NONPLANAR")
        else:
            tris=[tuple(t.loops) for t in original.loop_triangles if t.polygon_index==p.index]
            policies.append("NATIVE_OTHER")
        for t in tris:
            faces.append(tuple(original.loops[i].vertex_index for i in t))
            corners.extend(t);materials.append(p.material_index);smooth.append(p.use_smooth)
    mesh=bpy.data.meshes.new(original.name+"_explicit_copy")
    mesh.from_pydata(ps,[],faces);mesh.update()
    for m in original.materials:mesh.materials.append(m)
    for p,mat,sm in zip(mesh.polygons,materials,smooth):
        p.material_index=mat;p.use_smooth=sm
    newuv=mesh.uv_layers.new(name=uv.name)
    for i,j in enumerate(corners):newuv.data[i].uv=uv.data[j].uv
    mesh.normals_split_custom_set([tuple(original.corner_normals[j].vector) for j in corners])
    mesh.update();mesh.calc_loop_triangles()
    if len(mesh.loop_triangles)!=len(original.loop_triangles) or [tuple(v.co) for v in mesh.vertices]!=ps:
        raise ValueError("explicit copy geometry count/position drift")
    return mesh,{k:policies.count(k) for k in sorted(set(policies))}

def paired(out):
    out=Path(out)
    def emit(path):
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_yup=True,
                                 export_normals=True,export_texcoords=True)
    objects=sorted((o for o in bpy.context.scene.objects if o.type=="MESH"),key=lambda o:o.name)
    for ob in objects:record(ob.name,"pre_export",ob.data)
    emit(out)
    emit(out.with_name(out.stem+"-repeat.glb"))
    copies=[];policies={}
    try:
        for ob in objects:
            if "post_bevel" not in STAGES.get(ob.name,{}):continue
            original=ob.data
            mesh,policy=explicit_copy(ob)
            copies.append((ob,original,mesh));ob.data=mesh;policies[ob.name]=policy
        for ob,_,_ in copies:record(ob.name,"explicit_copy",ob.data)
        emit(out.with_name(out.stem+"-candidate.glb"))
        emit(out.with_name(out.stem+"-candidate-repeat.glb"))
    finally:
        for ob,original,mesh in copies:
            ob.data=original;bpy.data.meshes.remove(mesh)
    emit(out.with_name(out.stem+"-restored.glb"))
    out.with_suffix(".json").write_text(json.dumps({"stages":STAGES,"policies":policies},sort_keys=True,allow_nan=False))

def main():
    request,out=sys.argv[sys.argv.index("--")+1:]
    generator=HERE/"openwheel_detail_vehicle.py"
    code=generator.read_text()
    def replace(a,b):
        nonlocal code
        if code.count(a)!=1:raise ValueError("generator hook drift: "+a)
        code=code.replace(a,b)
    replace('            if part["bevel"]:', '            record(part["name"],"scaled_box",ob.data)\n            if part["bevel"]:')
    replace('                bpy.ops.object.modifier_apply(modifier=mod.name)',
            '                bpy.ops.object.modifier_apply(modifier=mod.name)\n                record(part["name"],"post_bevel",ob.data)')
    a='    bpy.ops.export_scene.gltf(filepath=str(a.output),export_format="GLB",export_yup=True,\n                             export_normals=True,export_texcoords=True)'
    replace(a,'    paired(a.output)')
    sys.argv=[str(generator),"--","--request",request,"--output",out,"--derived-lod","1"]
    exec(compile(code,str(generator),"exec"),{"__name__":"__main__","__file__":str(generator),
         "record":record,"paired":paired})

if __name__=="__main__":main()
