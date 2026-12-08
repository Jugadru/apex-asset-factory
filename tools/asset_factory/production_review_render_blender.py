"""Render an exact review candidate in Blender, without exporting a model."""
import bpy
import math
import sys
from mathutils import Vector
from pathlib import Path

source,out,expected=sys.argv[sys.argv.index("--")+1:]
out=Path(out)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=source)
scene=bpy.context.scene
meshes=[ob for ob in scene.objects if ob.type=="MESH"]
assert meshes
triangles=0
points=[]
for ob in meshes:
    ob.data.calc_loop_triangles()
    triangles+=len(ob.data.loop_triangles)
    points.extend(ob.matrix_world @ Vector(c) for c in ob.bound_box)
assert triangles==int(expected),(triangles,expected)
lo=Vector(tuple(min(p[i] for p in points) for i in range(3)))
hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
center=(lo+hi)*.5
extent=max(hi-lo)
assert extent>0 and all(math.isfinite(v) for p in points for v in p)
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=8
scene.cycles.use_denoising=True
scene.render.threads_mode="FIXED"
scene.render.threads=1
scene.render.resolution_x=960
scene.render.resolution_y=540
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGB"
scene.render.image_settings.color_depth="8"
scene.render.film_transparent=False
scene.world=bpy.data.worlds.new("Review world")
scene.world.use_nodes=True
background=scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value=(.16,.19,.23,1)
background.inputs["Strength"].default_value=.45
for name,direction,power,size in (
    ("Key",(3,4,5),1400,4),("Fill",(-4,-2,3),850,5),("Rim",(1,-5,5),1000,3)):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=power*(extent/4)**2
    data.shape="DISK"
    data.size=size*extent/4
    ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob)
    ob.location=center+Vector(direction)*extent/4
    ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
camera=bpy.data.cameras.new("Review Camera")
ob=bpy.data.objects.new("Review Camera",camera);scene.collection.objects.link(ob)
scene.camera=ob
camera.type="ORTHO"
for view,direction in (("front",(6,7,4.5)),("rear",(-6,-7,4.5))):
    ob.location=center+Vector(direction)*extent
    q=(center-ob.location).to_track_quat("-Z","Y")
    ob.rotation_euler=q.to_euler()
    local=[q.inverted() @ (p-center) for p in points]
    width=2*max(abs(p.x) for p in local)
    height=2*max(abs(p.y) for p in local)
    camera.ortho_scale=1.15*max(width,height*960/540)
    camera.clip_end=1000
    scene.render.filepath=str(out/("blender-"+view+".png"))
    bpy.ops.render.render(write_still=True)
print("APEX_REVIEW_BLENDER PASS",triangles,flush=True)
