"""Isolate UV0 variation without triangulating or editing the original generator."""
import json
import struct
import hashlib
from pathlib import Path
import sys
import bpy

HERE=Path(__file__).resolve().parent
STAGES={}
MODE=None

def uv_snapshot(name,stage,mesh):
    # Read UV/positions only: do not request normals or loop triangles.
    uv=mesh.uv_layers.active
    if uv is None:raise ValueError("missing box UV")
    rows=[]
    for p in mesh.polygons:
        corners=[]
        for i in p.loop_indices:
            co=tuple(mesh.vertices[mesh.loops[i].vertex_index].co)
            val=tuple(uv.data[i].uv)
            corners.append((co,val,struct.pack("<2f",*val).hex()))
        cs=tuple(corners)
        rows.append(min(cs[j:]+cs[:j] for j in range(len(cs))))
    STAGES.setdefault(name,{})[stage]=sorted(rows)

def warm(mesh):
    if MODE in ("warm_triangles","warm_both"):mesh.calc_loop_triangles()
    if MODE in ("warm_normals","warm_both"):
        # Materialize the lazy corner-normal cache without writing attributes.
        tuple(tuple(n.vector) for n in mesh.corner_normals)

def stage(name,phase,mesh):
    if MODE=="both" or MODE==phase:uv_snapshot(name,phase,mesh)

def emit(out):
    # Same exporter arguments as the original, with no tessellation hook.
    if MODE=="pre_export":
        for ob in sorted(bpy.context.scene.objects,key=lambda o:o.name):
            if ob.type=="MESH" and ob.data.uv_layers.active:
                uv_snapshot(ob.name,"pre_export",ob.data)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",export_yup=True,
                             export_normals=True,export_texcoords=True)
    out.with_suffix(".json").write_text(json.dumps(STAGES,sort_keys=True,allow_nan=False))

def main():
    global MODE
    request,out,MODE=sys.argv[sys.argv.index("--")+1:]
    if MODE not in ("none","scaled_box","post_bevel","both","pre_export","warm_triangles","warm_normals","warm_both"):raise ValueError("probe mode")
    generator=HERE/"openwheel_detail_vehicle.py"
    code=generator.read_text()
    def replace(a,b):
        nonlocal code
        if code.count(a)!=1:raise ValueError("generator hook drift: "+a)
        code=code.replace(a,b)
    if MODE.startswith("warm_"):
        replace('            if part["bevel"]:', '            if part["bevel"]:\n                warm(ob.data)')
    if MODE in ("scaled_box","both"):
        replace('            if part["bevel"]:', '            stage(part["name"],"scaled_box",ob.data)\n            if part["bevel"]:')
    if MODE in ("post_bevel","both"):
        replace('                bpy.ops.object.modifier_apply(modifier=mod.name)',
                '                bpy.ops.object.modifier_apply(modifier=mod.name)\n                stage(part["name"],"post_bevel",ob.data)')
    replace('    bpy.ops.export_scene.gltf(filepath=str(a.output),export_format="GLB",export_yup=True,\n                             export_normals=True,export_texcoords=True)','    emit(a.output)')
    sys.argv=[str(generator),"--","--request",request,"--output",out,"--derived-lod","1"]
    exec(compile(code,str(generator),"exec"),{"__name__":"__main__","__file__":str(generator),
        "stage":stage,"emit":emit,"warm":warm})

if __name__=="__main__":main()
