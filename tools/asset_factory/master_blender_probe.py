"""Blender-only master geometry probe. Never exports or replaces a car."""
import argparse
import json
from pathlib import Path
import runpy
import sys
import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from topology_feasibility import metrics

class BeforeExport(Exception):
    pass

def prepare(generator,request,lod,unused_output):
    # Execute the actual generator up to its single export call, preserving
    # __file__ and its original imports. Fail if that anchor changes.
    source=generator.read_text().splitlines()
    anchors=[i+1 for i,line in enumerate(source) if "bpy.ops.export_scene.gltf(" in line]
    if len(anchors)!=1:
        raise ValueError("expected one source export anchor")
    old=sys.argv[:]
    sys.argv=[str(generator),"--","--request",str(request),"--output",str(unused_output),"--derived-lod",str(lod)]
    def trace(frame,event,arg):
        if event=="line" and frame.f_code.co_filename==str(generator) and frame.f_lineno==anchors[0]:
            raise BeforeExport()
        return trace
    reached=False
    try:
        sys.settrace(trace)
        runpy.run_path(str(generator),run_name="__main__")
    except BeforeExport:
        reached=True
    finally:
        sys.settrace(None)
        sys.argv=old
    if not reached or unused_output.exists():
        raise ValueError("master probe did not stop before export")

def snapshot(mesh):
    mesh.calc_loop_triangles()
    positions=[tuple(v.co) for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    result=metrics(positions,triangles)
    layer=mesh.uv_layers.active
    zeros=0
    if layer:
        for t in mesh.loop_triangles:
            a,b,c=[layer.data[i].uv for i in t.loops]
            zeros+=abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))<=1e-12
    result["uv0_zero"]=zeros if layer else None
    result["materials"]=sorted({int(t.material_index) for t in mesh.loop_triangles})
    result["bounds"]=[[min(v[k] for v in positions),max(v[k] for v in positions)] for k in range(3)]
    return result

def object_contract(ob):
    # Capture actual world transform and world-space envelope, not only local bounds.
    world=[tuple(ob.matrix_world @ v.co) for v in ob.data.vertices]
    if not world:
        raise ValueError("empty master object")
    return {"matrix_world":[list(row) for row in ob.matrix_world],
            "world_bounds":[[min(v[k] for v in world),max(v[k] for v in world)] for k in range(3)],
            "material_slots":[slot.material.name if slot.material else None for slot in ob.material_slots]}


def main():
    p=argparse.ArgumentParser()
    for k in ("generator","request","output"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--lod",type=int,choices=(0,1,2),required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.output.exists():raise ValueError("new report required")
    prepare(a.generator.resolve(),a.request.resolve(),a.lod,a.output.with_suffix(".glb"))
    objects=sorted((o for o in bpy.context.scene.objects if o.type=="MESH"),key=lambda o:o.name)
    if not objects:raise ValueError("no native master objects")
    rows=[]
    for ob in objects:
        base=snapshot(ob.data)
        row={"name":ob.name,"master":base,"object_contract":object_contract(ob),"decimate_half":None}
        # Diagnostic on a disposable copy only. No change to master, no GLB export.
        if a.lod==0:
            copy=ob.copy();copy.data=ob.data.copy();bpy.context.collection.objects.link(copy)
            modifier=copy.modifiers.new("APEX diagnostic only","DECIMATE")
            modifier.decimate_type="COLLAPSE";modifier.ratio=.5
            try:
                bpy.context.view_layer.update()
                evaluated=copy.evaluated_get(bpy.context.evaluated_depsgraph_get())
                mesh=evaluated.to_mesh()
                try:row["decimate_half"]=snapshot(mesh)
                finally:evaluated.to_mesh_clear()
            finally:
                data=copy.data
                bpy.data.objects.remove(copy,do_unlink=True)
                bpy.data.meshes.remove(data)
            if snapshot(ob.data)!=base:
                raise ValueError("master geometry changed")
        rows.append(row)
    with a.output.open("x") as f:
        json.dump({"scope":"before GLB export; half-ratio native Blender diagnostic only",
                   "lod":a.lod,"objects":rows},f,allow_nan=False)
    print("APEX_MASTER_TOPOLOGY PASS",len(rows))

if __name__=="__main__":main()
