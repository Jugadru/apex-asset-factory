"""Native Blender import check for actual embedded PBR textures."""
import sys
import math
import json
import bpy

path,count,size,*options=sys.argv[sys.argv.index("--")+1:]
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=path)
materials={m for ob in bpy.context.scene.objects if ob.type=="MESH" for m in ob.data.materials}
assert len(materials)==int(count)
for m in materials:
    bs=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    assert all(bs.inputs[k].is_linked for k in ("Base Color","Metallic","Roughness")),m.name
    images={n.image for n in m.node_tree.nodes if n.type=="TEX_IMAGE" and n.image}
    assert len(images)==(3 if "--normal-maps" in options else 2) and all(tuple(im.size)==(int(size),int(size)) for im in images),m.name
    if "--normal-maps" in options:
        assert bs.inputs["Normal"].is_linked,m.name
        normal=bs.inputs["Normal"].links[0].from_node
        assert normal.type=="NORMAL_MAP" and normal.space=="TANGENT" and normal.inputs["Color"].is_linked,m.name
        image=normal.inputs["Color"].links[0].from_node.image
        assert image.colorspace_settings.name=="Non-Color",m.name
if "--uv-clean" in options:
    total=0
    for ob in bpy.context.scene.objects:
        if ob.type!="MESH":continue
        mesh=ob.data;mesh.calc_loop_triangles();uv=mesh.uv_layers[0].data
        for tri in mesh.loop_triangles:
            a,b,c=(uv[i].uv for i in tri.loops)
            assert abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))>1e-12,ob.name
            total+=1
    assert total>0
    print("APEX_UV_BLENDER PASS",total)
if "--normal-maps" in options:
    # Keep the original acceptance criteria; collect bounded repro evidence for
    # every invalid corner instead of stopping at the first object's name.
    count=0;invalid=0;examples=[];by_object={}
    def finite_values(values):
        return [float(v) if math.isfinite(v) else None for v in values]
    for ob in bpy.context.scene.objects:
        if ob.type!="MESH":continue
        mesh=ob.data;mesh.calc_loop_triangles();mesh.calc_tangents(uvmap=mesh.uv_layers[0].name)
        uv0=mesh.uv_layers[0].data
        triangles_by_loop={}
        for tri in mesh.loop_triangles:
            for li in tri.loops:
                triangles_by_loop.setdefault(li,[]).append(tri)
        try:
            for loop in mesh.loops:
                t=loop.tangent;n=mesh.corner_normals[loop.index].vector
                valid=(all(math.isfinite(v) for v in t)
                       and abs(t.length-1)<.005 and abs(t.dot(n))<.005
                       and abs(abs(loop.bitangent_sign)-1)<.005)
                count+=1
                if valid:continue
                invalid+=1
                by_object[ob.name]=by_object.get(ob.name,0)+1
                if len(examples)>=32:continue
                faces=[]
                for tri in triangles_by_loop.get(loop.index,[])[:8]:
                    faces.append({"polygon_index":tri.polygon_index,
                        "loop_indices":list(tri.loops),
                        "vertex_indices":list(tri.vertices),
                        "positions":[finite_values(mesh.vertices[i].co) for i in tri.vertices],
                        "uv0":[finite_values(uv0[i].uv) for i in tri.loops],
                        "corner_normals":[finite_values(mesh.corner_normals[i].vector) for i in tri.loops]})
                examples.append({"object":ob.name,"mesh":mesh.name,
                    "loop_index":loop.index,"vertex_index":loop.vertex_index,
                    "tangent":finite_values(t),"normal":finite_values(n),
                    "length":finite_values([t.length])[0],
                    "normal_dot":finite_values([t.dot(n)])[0],
                    "bitangent_sign":finite_values([loop.bitangent_sign])[0],
                    "triangles":faces})
        finally:
            mesh.free_tangents()
    assert count>0
    print("APEX_TANGENT_BLENDER_AUDIT "+json.dumps({
        "checked_corners":count,"invalid_corners":invalid,
        "invalid_by_object":by_object,"examples":examples,
        "examples_truncated":invalid>len(examples)},allow_nan=False),flush=True)
    if invalid:
        raise AssertionError(f"Blender tangent gate: {invalid} invalid corners")
    print("APEX_TANGENT_BLENDER PASS",count)
if "--uv-atlas" in options:
    total=0;uv_pairs=[]
    for ob in bpy.context.scene.objects:
        if ob.type!="MESH":continue
        mesh=ob.data;mesh.calc_loop_triangles()
        assert len(mesh.uv_layers)==2,ob.name
        uv=mesh.uv_layers[1].data;uv0=mesh.uv_layers[0].data
        for tri in mesh.loop_triangles:
            a,b,c=(uv[i].uv for i in tri.loops)
            assert all(math.isfinite(x) and 0<=x<=1 for q in (a,b,c) for x in q),ob.name
            assert abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))>1e-12,ob.name
            uv_pairs.append([[float(uv0[i].uv.x),float(uv0[i].uv.y),float(uv[i].uv.x),float(uv[i].uv.y)] for i in tri.loops])
            total+=1
    assert total>0
    if "--uv-audit-output" in options:
        with open(options[options.index("--uv-audit-output")+1],"x",encoding="utf-8") as f:json.dump(uv_pairs,f,allow_nan=False,separators=(",",":"))
    print("APEX_UV2_BLENDER PASS",total)
print("APEX_PBR_BLENDER PASS",len(materials))
