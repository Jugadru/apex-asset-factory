extends SceneTree
const Adapter=preload("res://indexed_cache_audit_adapter.gd")
const Bank=preload("res://directional_bank.gd")
func _initialize():run.call_deferred()
func load_pair(base:String,pair:String)->Dictionary:
    var dir:=base.path_join("pages")
    var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("manifest.json")))
    var rows:Array=JSON.parse_string(FileAccess.get_file_as_string(base.path_join("rows.json")))
    var groups:Dictionary={}
    for p in m.groups:
        var k:String=p.prefix.get_slice("-",0)
        if not groups.has(k):groups[k]=[]
        groups[k].append(p)
    var textures:Dictionary={}
    for k in groups:
        var pages:Array=groups[k]
        pages.sort_custom(func(a,b):return int(a.layer)<int(b.layer))
        var arr:Array=[]
        for c in ["col","orm","nor"]:
            for mip in range(3):
                var images:Array[Image]=[]
                var w:int=int(pages[0].shape[0])>>mip
                var h:int=int(pages[0].shape[1])>>mip
                for p in pages:
                    var bytes:=FileAccess.get_file_as_bytes(dir.path_join(p.prefix+"-"+c+"-"+str(mip)+".raw"))
                    var im:=Image.create_from_data(w,h,false,Image.FORMAT_RG8 if c=="nor" else Image.FORMAT_RGBA8,bytes)
                    if im==null or im.get_data()!=bytes:quit(3);return {}
                    images.append(im)
                var tex:=Texture2DArray.new()
                if tex.create_from_images(images)!=OK or tex.has_mipmaps():quit(4);return {}
                for i in range(images.size()):
                    if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(5);return {}
                arr.append(tex)
        textures[k]=arr
    var scene:=load("res://"+pair+"/asset.glb") as PackedScene
    if scene==null:quit(6);return {}
    var car:=scene.instantiate() as Node3D
    root.add_child(car)
    var bounds:AABB
    var first:=true
    for part:MeshInstance3D in car.find_children("*","MeshInstance3D",true,false):
        var box:=part.global_transform*part.get_aabb()
        bounds=box if first else bounds.merge(box);first=false
    if first:quit(7);return {}
    var res:Dictionary=Adapter.build(car,rows,m,textures,load("res://separable_cached.gdshader"))
    if res.get("status")!="PASS":print("AGL032_SCENE_FAIL ",res);quit(8);return {}
    var bank:=Bank.load_bank(base.path_join("tail"))
    if bank.size()!=4:quit(12);return {}
    var controls:Dictionary={}
    var cm:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(base.path_join("coverage").path_join("manifest.json")))
    var images:Array[Image]=[]
    for layer in range(int(cm.pages)):
        var raw:=FileAccess.get_file_as_bytes(base.path_join("coverage").path_join("coverage-%d.raw"%layer))
        var im:=Image.create_from_data(int(cm.page_size),int(cm.page_size),false,Image.FORMAT_RGBA8,raw)
        if im==null or im.get_data()!=raw:quit(20);return {}
        images.append(im)
    var tex:=Texture2DArray.new()
    if tex.create_from_images(images)!=OK:quit(21);return {}
    for i in range(images.size()):
        if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(22);return {}
    controls["coverage_col"]=tex
    var raw:=FileAccess.get_file_as_bytes(base.path_join("coverage").path_join("coverage_lookup.raw"))
    var lookup:=Image.create_from_data(int(cm.metadata_width),int(cm.metadata_height),false,Image.FORMAT_RGBAF,raw)
    var lookup_tex:=ImageTexture.create_from_image(lookup)
    if lookup_tex.get_image().get_data()!=raw:quit(23);return {}
    controls["coverage_lookup"]=lookup_tex
    var surfaces:=0
    for q in res.parts:
        surfaces+=q.candidate.get_surface_count()
        for i in range(q.candidate.get_surface_count()):
            var mat:ShaderMaterial=q.candidate.surface_get_material(i)
            for k in bank:mat.set_shader_parameter(k,bank[k])
            for k in controls:mat.set_shader_parameter(k,controls[k])
    return {"car":car,"res":res,"bounds":bounds,"surfaces":surfaces}
# Conservative world AABB vs all six camera planes; Godot outward normals.
func visible_box(box:AABB,planes:Array[Plane])->bool:
    for plane in planes:
        var inside:=false
        for k in range(8):
            if plane.distance_to(box.get_endpoint(k))<=0.0001:inside=true;break
        if not inside:return false
    return true
func pack_transform(buf:PackedFloat32Array,k:int,t:Transform3D,id:int)->PackedFloat32Array:
    buf[k]=t.basis.x.x;buf[k+1]=t.basis.y.x;buf[k+2]=t.basis.z.x;buf[k+3]=t.origin.x
    buf[k+4]=t.basis.x.y;buf[k+5]=t.basis.y.y;buf[k+6]=t.basis.z.y;buf[k+7]=t.origin.y
    buf[k+8]=t.basis.x.z;buf[k+9]=t.basis.y.z;buf[k+10]=t.basis.z.z;buf[k+11]=t.origin.z
    buf[k+12]=float(id);buf[k+13]=0.0;buf[k+14]=0.0;buf[k+15]=0.0
    return buf
func run():
    var args:=OS.get_cmdline_user_args()
    if args.size()!=2:quit(2);return
    root.size=Vector2i(960,540);root.mesh_lod_threshold=0.0
    var r:=load_pair(args[0].path_join("2012-1"),"2012-1")
    if r.is_empty():quit(36);return
    var car:Node3D=r.car
    car.position=Vector3(4.5,0,0)
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color.WHITE;env.environment.ambient_light_energy=0.5;root.add_child(env)
    var light:=DirectionalLight3D.new();root.add_child(light);light.rotation_degrees=Vector3(-45,-35,0);light.light_energy=2.0
    var cam:=Camera3D.new();root.add_child(cam);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.current=true;cam.position=Vector3(0,4,8);cam.look_at(Vector3(0,1,0));cam.size=3.0;cam.cull_mask=1
    var sphere:=MeshInstance3D.new();var sm:=SphereMesh.new();sm.radius=0.85;sm.height=1.7;sphere.mesh=sm;sphere.position=Vector3(0,1,0);sphere.layers=1;var mirror:=StandardMaterial3D.new();mirror.albedo_color=Color.WHITE;mirror.metallic=1.0;mirror.roughness=0.0;sphere.material_override=mirror;root.add_child(sphere)
    var box:AABB;var first:=true
    for q in r.res.parts:
        var part:MeshInstance3D=q.node;part.layers=2
        var bb:AABB=part.global_transform*q.candidate.get_aabb();box=bb if first else box.merge(bb);first=false
    if visible_box(box,cam.get_frustum()):quit(42);return
    var glow:=StandardMaterial3D.new();glow.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED;glow.albedo_color=Color(1.0,0.15,0.04);glow.emission_enabled=true;glow.emission=Color(1,0.15,0.04);glow.emission_energy_multiplier=3.0
    var marker:=MeshInstance3D.new();var bm:=BoxMesh.new();bm.size=Vector3(2,2,2);marker.mesh=bm;marker.position=Vector3(4.5,1,0);marker.layers=2;marker.material_override=glow;root.add_child(marker);marker.hide()
    for mode in ["marker","emissive_car","original_car"]:
        for q in r.res.parts:q.node.material_override=glow if mode=="emissive_car" else null
        for route in ["all","camera_only","restore","repeat","probe_off"]:
            car.visible=mode!="marker" and route!="camera_only"
            marker.visible=mode=="marker" and route!="camera_only"
            var probe:=ReflectionProbe.new();probe.position=Vector3(0,1,0);probe.size=Vector3(14,8,14);probe.max_distance=16.0;probe.update_mode=ReflectionProbe.UPDATE_ONCE;probe.cull_mask=2;probe.reflection_mask=1;probe.interior=true;probe.intensity=2.0;probe.ambient_mode=ReflectionProbe.AMBIENT_DISABLED
            if route!="probe_off":root.add_child(probe)
            for i in range(30):await RenderingServer.frame_post_draw
            var pic:=root.get_texture().get_image()
            if pic.save_png(args[1].path_join(mode+"-"+route+".png"))!=OK:quit(39);return
            if route!="probe_off":root.remove_child(probe)
            probe.free()
            await process_frame
    print("AGL033R14_REFLECTION_COMPLETE")
    quit()
