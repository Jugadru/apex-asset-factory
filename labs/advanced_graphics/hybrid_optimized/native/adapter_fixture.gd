extends SceneTree
const Adapter=preload("res://scene_adapter.gd")
func _initialize():run.call_deferred()
func run():
    var car:=Node3D.new();root.add_child(car)
    var pivot:=Node3D.new();pivot.name="WheelPivot";car.add_child(pivot);pivot.position=Vector3(2,1,-3);pivot.rotation=Vector3(.2,.3,.4)
    var part:=MeshInstance3D.new();part.name="Wheel";pivot.add_child(part);part.position=Vector3(1,2,3)
    var a:Array=[];a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX]=PackedVector3Array([Vector3.ZERO,Vector3.RIGHT,Vector3.UP])
    a[Mesh.ARRAY_NORMAL]=PackedVector3Array([Vector3.BACK,Vector3.BACK,Vector3.BACK])
    a[Mesh.ARRAY_TANGENT]=PackedFloat32Array([1,0,0,1,1,0,0,1,1,0,0,1])
    a[Mesh.ARRAY_TEX_UV]=PackedVector2Array([Vector2(.1,.1),Vector2(.2,.1),Vector2(.1,.2)])
    a[Mesh.ARRAY_TEX_UV2]=PackedVector2Array([Vector2(.3,.3),Vector2(.4,.3),Vector2(.3,.4)])
    a[Mesh.ARRAY_INDEX]=PackedInt32Array([0,1,2])
    var mesh:=ArrayMesh.new();mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a);part.mesh=mesh
    var source:=mesh.surface_get_arrays(0);var p:Array=[];var n:Array=[];var uv:Array=[]
    for v in source[Mesh.ARRAY_VERTEX]:p.append_array([v.x,v.y,v.z])
    for v in source[Mesh.ARRAY_NORMAL]:n.append_array([v.x,v.y,v.z])
    for v in source[Mesh.ARRAY_TEX_UV2]:uv.append_array([v.x,v.y])
    var rows:Array=[{"component":"Wheel","surface":0,"p":p,"n":n,"uv":uv,"ids":[0,1,2],"frames":[1,0,0,1,1,0,0,1,1,0,0,1]}]
    var remap:Dictionary={"surface":0,"faces":[0],"shape":[16,16],"layer":0,"uv":[[[.5,.5],[.75,.5],[.5,.75]]]}
    var m:Dictionary={"triangles":1,"uv_remap":[remap]}
    var im:=Image.create(16,16,false,Image.FORMAT_RGBA8);im.fill(Color.WHITE)
    var images:Array[Image]=[im];var texture:=Texture2DArray.new();texture.create_from_images(images)
    var textures:Dictionary={"16x16":[texture,texture,texture,texture,texture,texture,texture,texture,texture]}
    var original:=Adapter.snapshot(car)
    var s:Dictionary=Adapter.build(car,rows,m,textures,load("res://optimized.gdshader"))
    if s.get("status")!="PASS":print(s);quit(1);return
    if Adapter.snapshot(car)!=original or part.mesh==mesh:quit(2);return
    var before:=part.global_transform;var pivot_before:=pivot.transform;pivot.rotate_y(.5)
    if part.global_transform==before:quit(3);return
    pivot.transform=pivot_before
    Adapter.restore(s.parts)
    if part.mesh!=mesh or Adapter.snapshot(car)!=original:quit(4);return
    var bad:Dictionary=m.duplicate(true);bad.uv_remap[0].faces=[0,0];bad.uv_remap[0].uv.append(bad.uv_remap[0].uv[0])
    if Adapter.build(car,rows,bad,textures,load("res://optimized.gdshader")).has("status") or part.mesh!=mesh:quit(5);return
    print("AGL032_HIERARCHY_FIXTURE PASS original nodes, transforms, pivot movement, rollback, rejected duplicate face")
    quit()
