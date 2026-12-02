import json, math, sys
from pathlib import Path
import bpy

def unwrap(parts):
    vertices=[]; faces=[]; spans=[]
    for part in parts:
        start=len(faces); welded={}
        pos,ids=part['positions'],part['indices']
        for j in range(0,len(ids),3):
            tri=[]
            for idx in ids[j:j+3]:
                key=tuple(pos[idx])
                if key not in welded:
                    welded[key]=len(vertices); vertices.append(key)
                tri.append(welded[key])
            if len(set(tri))!=3: raise ValueError('coincident triangle corners')
            faces.append(tuple(tri))
        spans.append((start,len(faces)))
    mesh=bpy.data.meshes.new('APEX chart proxy'); mesh.from_pydata(vertices,[],faces)
    if mesh.validate(verbose=True): raise ValueError('proxy geometry required repair')
    mesh.update()
    if [tuple(p.vertices) for p in mesh.polygons]!=faces: raise ValueError('proxy face correspondence drift')
    ob=bpy.data.objects.new('APEX chart proxy',mesh); bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
    layer=mesh.uv_layers.new(name='UV2'); mesh.uv_layers.active=layer
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    result=bpy.ops.uv.smart_project(angle_limit=math.radians(66),margin_method='FRACTION',island_margin=6/2048,area_weight=0.0,correct_aspect=False,scale_to_bounds=True)
    if 'FINISHED' not in result: raise RuntimeError('native unwrap failed')
    bpy.ops.object.mode_set(mode='OBJECT')
    if [tuple(p.vertices) for p in mesh.polygons]!=faces: raise ValueError('unwrap face correspondence drift')
    layer=mesh.uv_layers['UV2']
    pad=2/2048; scale=1-2*pad
    return [[(pad+scale*float(layer.data[i].uv.x),pad+scale*(1-float(layer.data[i].uv.y))) for p in mesh.polygons[a:b] for i in p.loop_indices] for a,b in spans]

if __name__=='__main__':
    src,dst=sys.argv[sys.argv.index('--')+1:]; result=unwrap(json.loads(Path(src).read_text())); Path(dst).write_text(json.dumps(result,allow_nan=False)); print('APEX_CONTINUOUS_UV2_PLAN PASS')
