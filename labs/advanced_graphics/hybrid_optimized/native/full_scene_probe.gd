extends SceneTree
const Adapter=preload("res://scene_adapter.gd")
func _initialize():run.call_deferred()
func run():
    var args:=OS.get_cmdline_user_args()
    if args.size()!=3:quit(2);return
    root.size=Vector2i(960,540)
    root.mesh_lod_threshold=0.0
    var dir:=args[0]
    var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("manifest.json")))
    var rows:Array=JSON.parse_string(FileAccess.get_file_as_string(args[1]))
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
                    if im==null or im.get_data()!=bytes:quit(3);return
                    images.append(im)
                var tex:=Texture2DArray.new()
                if tex.create_from_images(images)!=OK or tex.has_mipmaps():quit(4);return
                for i in range(images.size()):
                    if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(5);return
                arr.append(tex)
        textures[k]=arr
    var scene:=load("res://asset.glb") as PackedScene
    if scene==null:quit(6);return
    var car:=scene.instantiate() as Node3D
    root.add_child(car)
    var bounds:AABB
    var first:=true
    for part:MeshInstance3D in car.find_children("*","MeshInstance3D",true,false):
        var box:=part.global_transform*part.get_aabb()
        bounds=box if first else bounds.merge(box);first=false
    if first:quit(7);return
    var res:Dictionary=Adapter.build(car,rows,m,textures,load("res://optimized.gdshader"))
    if res.get("status")!="PASS":print("AGL032_SCENE_FAIL ",res);quit(8);return
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(0.8,0.84,1.0);env.environment.ambient_light_energy=0.45;root.add_child(env)
    var light:=DirectionalLight3D.new();light.rotation_degrees=Vector3(-45,-35,0);light.light_energy=1.5;root.add_child(light)
    var fill:=DirectionalLight3D.new();fill.rotation_degrees=Vector3(-25,145,0);fill.light_energy=0.55;root.add_child(fill)
    var cam:=Camera3D.new();root.add_child(cam);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.current=true
    var offsets=[Vector3(6,4.5,-7),Vector3(-6,4.5,7),Vector3(7,8,1)]
    for scale in [1,2,4]:
        cam.size=bounds.size.z*.9*float(scale)
        for v in range(3):
            cam.position=bounds.get_center()+offsets[v];cam.look_at(bounds.get_center())
            for mode in ["mask","lit"]:
                for q in res.parts:
                    for i in range(q.candidate.get_surface_count()):
                        q.candidate.surface_get_material(i).set_shader_parameter("mask_mode",mode=="mask")
                for frame in range(4):await process_frame
                await RenderingServer.frame_post_draw
                var image:=root.get_texture().get_image()
                if image==null or image.get_size()!=Vector2i(960,540) or image.save_png(args[2].path_join("s%d-v%d-%s.png"%[scale,v,mode]))!=OK:quit(9);return
    if Adapter.snapshot(car)!=res.hierarchy:quit(10);return
    # Static full-vehicle stress test; no physics or mixed grid claim.
    var clones:Array[Node3D]=[]
    var spacing:float=maxf(bounds.size.x,bounds.size.z)*1.4
    for amount in [1,5,10,20,40]:
        while clones.size()<amount-1:
            var copy:=car.duplicate() as Node3D
            var idx:int=clones.size()+1
            copy.position=car.position+Vector3(float(idx%8)*spacing,0,float(int(idx/8))*spacing)
            root.add_child(copy);clones.append(copy)
        var center:=bounds.get_center()+Vector3(float(mini(amount,8)-1)*spacing/2,0,float(int((amount-1)/8))*spacing/2)
        cam.size=maxf(bounds.size.x,bounds.size.z)*maxf(1.2,sqrt(float(amount))*2.3)
        cam.position=center+Vector3(0,20,18);cam.look_at(center)
        for warm in range(5):await RenderingServer.frame_post_draw
        var ticks:Array=[]
        for j in range(20):
            var t:=Time.get_ticks_usec()
            await RenderingServer.frame_post_draw
            ticks.append(Time.get_ticks_usec()-t)
        ticks.sort()
        print("AGL032_FULL_GRID ",JSON.stringify({"instances":amount,"triangles_nominal":res.triangles*amount,"median_ms":float(ticks[10])/1000,"p95_ms":float(ticks[18])/1000,"scope":"static full scene copies; software wall frame cadence"}))
    for copy in clones:copy.queue_free()
    Adapter.restore(res.parts)
    if Adapter.snapshot(car)!=res.hierarchy:quit(11);return
    print("AGL032_FULL_SCENE ",JSON.stringify({"status":"PASS","triangles":res.triangles,"parts":res.parts.size(),"hierarchy_unchanged":true,"views":3,"scales":3,"promotion":"BLOCKED"}))
    quit()
