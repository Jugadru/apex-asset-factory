extends SceneTree
func _initialize():run.call_deferred()
func run():
    root.size=Vector2i(640,80)
    var args:=OS.get_cmdline_user_args()
    var pos:=PackedVector3Array()
    var aux:=PackedFloat32Array()
    for i in range(32):
        var x:=float(i)-16.0
        var id:=float(i*1057)
        for v in [Vector3(x,-.5,0),Vector3(x+1,-.5,0),Vector3(x+1,.5,0),Vector3(x,-.5,0),Vector3(x+1,.5,0),Vector3(x,.5,0)]:
            pos.append(v);aux.append_array([0,0,id,id])
    var a:Array=[];a.resize(Mesh.ARRAY_MAX);a[Mesh.ARRAY_VERTEX]=pos;a[Mesh.ARRAY_CUSTOM0]=aux
    var mesh:=ArrayMesh.new();mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a,[],{},Mesh.ARRAY_CUSTOM_RGBA_FLOAT<<Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
    var mat:=ShaderMaterial.new();mat.shader=load("res://diagnostic.gdshader");mat.set_shader_parameter("mode",1)
    var obj:=MeshInstance3D.new();obj.mesh=mesh;obj.material_override=mat;root.add_child(obj)
    var cam:=Camera3D.new();root.add_child(cam);cam.position=Vector3(0,0,5);cam.look_at(Vector3.ZERO);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.size=4;cam.current=true
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(0.8,0.84,1.0);env.environment.ambient_light_energy=.45;root.add_child(env)
    for i in range(4):await process_frame
    await RenderingServer.frame_post_draw
    var im:=root.get_texture().get_image()
    if im.save_png(args[0])!=OK:quit(2);return
    var values:Array=[]
    for i in range(32):
        var c:=im.get_pixel(10+20*i,40)
        values.append([c.r8,c.g8,c.b8])
    print("AGL033_ID_PALETTE ",JSON.stringify(values))
    quit()
