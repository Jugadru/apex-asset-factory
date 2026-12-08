extends SceneTree
const Adapter=preload("res://recovery_grouped_adapter.gd")
func _initialize():run.call_deferred()
func run():
    var args:=OS.get_cmdline_user_args()
    if args.size()!=4:quit(2);return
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
    var res:Dictionary=Adapter.build(car,rows,m,textures,load("res://recovery_grouped.gdshader"))
    if res.get("status")!="PASS":print("AGL032_SCENE_FAIL ",res);quit(8);return
    var atlas:Dictionary={}
    for c in ["albedo","roughness","metallic","ao","normal"]:
        var im:=Image.load_from_file(args[3].path_join(c+".png"))
        if im==null or im.get_size()!=Vector2i(2048,2048) or im.generate_mipmaps(c=="normal")!=OK:quit(12);return
        atlas[c]=ImageTexture.create_from_image(im)
    var diagnostic:=ShaderMaterial.new();diagnostic.shader=load("res://diagnostic.gdshader")
    var mapping:=FileAccess.open(args[2].path_join("ids.json"),FileAccess.WRITE)
    if mapping==null:quit(13);return
    mapping.store_string(JSON.stringify(res.id_map));mapping.close()
    var surfaces:=0
    for q in res.parts:
        surfaces+=q.candidate.get_surface_count()
        for i in range(q.candidate.get_surface_count()):
            var mat:ShaderMaterial=q.candidate.surface_get_material(i)
            for c in ["albedo","roughness","metallic","ao","normal"]:
                mat.set_shader_parameter("fallback_"+{"albedo":"col","roughness":"rough","metallic":"metal","ao":"ao","normal":"nor"}[c],atlas[c])
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(0.8,0.84,1.0);env.environment.ambient_light_energy=0.45;root.add_child(env)
    var light:=DirectionalLight3D.new();light.rotation_degrees=Vector3(-45,-35,0);light.light_energy=1.5;root.add_child(light)
    var fill:=DirectionalLight3D.new();fill.rotation_degrees=Vector3(-25,145,0);fill.light_energy=0.55;root.add_child(fill)
    var cam:=Camera3D.new();root.add_child(cam);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.current=true
    var offsets=[Vector3(6,4.5,-7),Vector3(-6,4.5,7),Vector3(7,8,1)]
    for scale in [1,2,4]:
        cam.size=bounds.size.z*.9*float(scale)
        for v in range(3):
            cam.position=bounds.get_center()+offsets[v];cam.look_at(bounds.get_center())
            for mode in ["mask","lit","pure","chart","triangle","weight"]:
                var is_diag:bool=mode in ["chart","triangle","weight"]
                if is_diag:diagnostic.set_shader_parameter("mode",["chart","triangle","weight"].find(mode))
                for q in res.parts:
                    q.node.material_override=diagnostic if is_diag else null
                    for i in range(q.candidate.get_surface_count()):
                        var mat:ShaderMaterial=q.candidate.surface_get_material(i)
                        mat.set_shader_parameter("mask_mode",mode=="mask")
                        mat.set_shader_parameter("recovery_enabled",mode!="pure")
                
                for frame in range(4):await process_frame
                await RenderingServer.frame_post_draw
                var image:=root.get_texture().get_image()
                if image==null or image.get_size()!=Vector2i(960,540) or image.save_png(args[2].path_join("s%d-v%d-%s.png"%[scale,v,mode]))!=OK:quit(9);return
    for q in res.parts:
        q.node.material_override=null
        for i in range(q.candidate.get_surface_count()):
            q.candidate.surface_get_material(i).set_shader_parameter("recovery_enabled",true)
    if Adapter.snapshot(car)!=res.hierarchy:quit(10);return
    # Full scenes only. Identical meshes and materials are shared by clones.
    var clones:Array[Node3D]=[]
    var spacing:float=maxf(bounds.size.x,bounds.size.z)*1.4
    var wheel_paths:Array=[]
    for q in res.parts:
        if str(q.node.name).begins_with("Wheel_"):wheel_paths.append(q.path)
    for amount in [1,5,10,20,40]:
        while clones.size()<amount-1:
            var copy:=car.duplicate() as Node3D
            var idx:int=clones.size()+1
            copy.position=car.position+Vector3(float(idx%8)*spacing,0,float(int(idx/8))*spacing)
            root.add_child(copy);clones.append(copy)
            for q in res.parts:
                var inst:=copy.get_node(q.path) as MeshInstance3D
                if inst==null or inst.mesh.get_rid()!=q.candidate.get_rid():quit(14);return
        var all:Array=[car];all.append_array(clones)
        var grid_bounds:=bounds
        for inst in clones:grid_bounds=grid_bounds.merge(AABB(bounds.position+inst.position-car.position,bounds.size))
        var center:=grid_bounds.get_center()
        cam.position=center+Vector3(0,20,18);cam.look_at(center)
        var projected:=Vector2.ZERO
        for i in range(8):
            var q:Vector3=grid_bounds.get_endpoint(i)-center
            projected.x=maxf(projected.x,absf(q.dot(cam.global_transform.basis.x)))
            projected.y=maxf(projected.y,absf(q.dot(cam.global_transform.basis.y)))
        cam.size=2.2*maxf(projected.y,projected.x*540.0/960.0)
        for mode in ["static","wheel_local_probe"]:
            if mode=="wheel_local_probe" and wheel_paths.is_empty():
                print("AGL033R3_GRID ",JSON.stringify({"instances":amount,"mode":mode,"status":"NOT_RUN","reason":"no Wheel_ node"}))
                continue
            for warm in range(4):await RenderingServer.frame_post_draw
            var ticks:Array=[];var draws:Array=[];var primitives:Array=[]
            for j in range(12):
                var t:=Time.get_ticks_usec()
                if mode=="wheel_local_probe":
                    for inst in all:
                        for path in wheel_paths:
                            var wheel:=inst.get_node(path) as Node3D
                            wheel.transform=res.hierarchy[path]
                            wheel.rotate_object_local(Vector3.RIGHT,float(j)*.15)
                await RenderingServer.frame_post_draw
                ticks.append(Time.get_ticks_usec()-t)
                draws.append(root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME))
                primitives.append(root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME))
            for inst in all:
                for path in wheel_paths:inst.get_node(path).transform=res.hierarchy[path]
            ticks.sort();draws.sort();primitives.sort()
            print("AGL033R3_GRID ",JSON.stringify({"instances":amount,"mode":mode,"triangles_nominal":res.triangles*amount,"surfaces_per_car":surfaces,"median_ms":float(ticks[6])/1000,"p95_ms":float(ticks[11])/1000,"draw_calls_median":draws[6],"primitives_median":primitives[6],"wheel_nodes":wheel_paths.size(),"shared_mesh_rid":true,"scope":"static or local wheel-axis probe, no physics, software wall frame cadence"}))
    for copy in clones:copy.queue_free()
    Adapter.restore(res.parts)
    if Adapter.snapshot(car)!=res.hierarchy:quit(11);return
    print("AGL033R3_FULL_SCENE ",JSON.stringify({"status":"PASS","triangles":res.triangles,"parts":res.parts.size(),"hierarchy_unchanged":true,"views":3,"scales":3,"promotion":"BLOCKED"}))
    quit()
