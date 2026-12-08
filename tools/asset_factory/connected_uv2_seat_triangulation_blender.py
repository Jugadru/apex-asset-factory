"""Experimental explicit triangulation of the beveled LOD1 cockpit seat.

Execute the unchanged generator with a single in-memory pre-export hook.
Never write to the generator or source GLB.
"""
import sys
from pathlib import Path
import json
import bpy
import bmesh

HERE=Path(__file__).resolve().parent

def explicit_seat():
    seat=bpy.data.objects.get("Cockpit_Seat")
    if seat is None or seat.type!="MESH":raise ValueError("missing seat")
    original=seat.data
    mesh=original.copy()
    seat.data=mesh
    before={tuple(v.co) for v in mesh.vertices}
    mesh.calc_loop_triangles();count=len(mesh.loop_triangles)
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        faces=sorted((f for f in bm.faces if len(f.verts)>3),key=lambda f:f.index)
        if not faces:raise ValueError("expected beveled seat polygon faces")
        bmesh.ops.triangulate(bm,faces=faces,quad_method="FIXED",ngon_method="EAR_CLIP")
        bm.to_mesh(mesh)
    finally:bm.free()
    mesh.update();mesh.calc_loop_triangles()
    if {tuple(v.co) for v in mesh.vertices}!=before or len(mesh.loop_triangles)!=count or any(len(p.vertices)!=3 for p in mesh.polygons):
        raise ValueError("seat triangulation changed vertices or triangle count")
    print("APEX_SEAT_EXPLICIT_TRIANGULATION "+json.dumps({"vertices":len(before),"triangles":count,"polygon_faces_triangulated":len(faces)},sort_keys=True))

    return seat,original,mesh

def paired_export(out):
    # All exports share precisely the same generated scene. Only the seat
    # datablock is swapped; the original datablock is never edited.
    out=Path(out)
    def emit(path):
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_yup=True,
                                 export_normals=True,export_texcoords=True)
    emit(out.with_name(out.stem+"-base-a.glb"))
    emit(out.with_name(out.stem+"-base-b.glb"))
    seat,original,mesh=explicit_seat()
    try:
        emit(out)
        emit(out.with_name(out.stem+"-repeat.glb"))
    finally:
        seat.data=original
        bpy.data.meshes.remove(mesh)
    emit(out.with_name(out.stem+"-restored.glb"))

def main():
    request,out=sys.argv[sys.argv.index("--")+1:]
    generator=HERE/"openwheel_detail_vehicle.py"
    code=generator.read_text()
    anchor="    bpy.ops.export_scene.gltf(filepath=str(a.output),"
    if code.count(anchor)!=1:raise ValueError("generator export hook drift")
    end='export_normals=True,export_texcoords=True)'
    start=code.index(anchor);stop=code.index(end,start)+len(end)
    code=code[:start]+"    paired_export(a.output)"+code[stop:]
    sys.argv=[str(generator),"--","--request",request,"--output",out,"--derived-lod","1"]
    exec(compile(code,str(generator),"exec"),{"__name__":"__main__","__file__":str(generator),"paired_export":paired_export})

if __name__=="__main__":main()
