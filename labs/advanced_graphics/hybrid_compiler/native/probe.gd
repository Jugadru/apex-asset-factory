extends SceneTree
const CHANNELS=["albedo","roughness","metallic","ao","normal"]
const NAMES=["col","rough","metal","ao","nor"]
func _initialize():run.call_deferred()
func run():
    root.size=Vector2i(512,288)
    root.mesh_lod_threshold=0.0
    var args:=OS.get_cmdline_user_args()
    var shader:=load("res://hybrid.gdshader") as Shader
    var reference_shader:=load("res://reference.gdshader") as Shader
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(0.8,0.84,1.0);env.environment.ambient_light_energy=0.45;root.add_child(env)
    var light:=DirectionalLight3D.new();light.rotation_degrees=Vector3(-45,-35,0);light.light_energy=1.5;root.add_child(light)
    var fill:=DirectionalLight3D.new();fill.rotation_degrees=Vector3(-25,145,0);fill.light_energy=0.55;root.add_child(fill)
    var cam:=Camera3D.new();root.add_child(cam);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.current=true
    for pair in ["2012-1","2012-2","gt-1","gt-2","endurance-1","endurance-2"]:
        var dir:String=args[0].path_join(pair)
        var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("manifest.json")))
        var groups:Dictionary={}
        for page in m.layers:
            var key:String="%dx%d"%[int(page.shape[0]),int(page.shape[1])]
            if not groups.has(key):groups[key]=[]
            groups[key].append(page)
        var textures:Dictionary={};var old:Array=[];var count:int=0;var verified:int=0
        for c in CHANNELS:
            var im:=Image.load_from_file(dir.path_join("old-"+c+".png"))
            if im.generate_mipmaps(c=="normal")!=OK:quit(2);return
            old.append(ImageTexture.create_from_image(im))
        for key in groups:
            var pages:Array=groups[key];pages.sort_custom(func(a,b):return int(a.layer)<int(b.layer))
            var w:int=int(pages[0].shape[0]);var h:int=int(pages[0].shape[1]);var arrays:Array=[]
            for c in CHANNELS:
                for mip in range(3):
                    var images:Array[Image]=[]
                    var ww:int=w>>mip;var hh:int=h>>mip;var offset:int=0
                    for prev in range(mip):offset+=(w>>prev)*(h>>prev)*4
                    for page in pages:
                        var bytes:=FileAccess.get_file_as_bytes(dir.path_join(page.prefix+"-"+c+".raw")).slice(offset,offset+ww*hh*4)
                        var im:=Image.create_from_data(ww,hh,false,Image.FORMAT_RGBA8,bytes)
                        if im==null or im.is_empty() or im.get_data()!=bytes:print("IMAGE_FAIL ",pair," ",key," ",c," ",mip);quit(3);return
                        images.append(im)
                    var tex:=Texture2DArray.new()
                    if tex.create_from_images(images)!=OK or tex.get_layers()!=images.size() or tex.has_mipmaps():print("ARRAY_FAIL ",pair," ",key," ",c," ",mip);quit(4);return
                    for i in range(images.size()):
                        var readback:=tex.get_layer_data(i)
                        if readback==null or readback.get_data()!=images[i].get_data():print("READBACK_FAIL ",pair," ",key," ",c," ",mip);quit(5);return
                        verified+=readback.get_data().size();count+=1
                    arrays.append(tex)
            textures[key]=arrays
        var bodies:Array=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("body.json")))
        var node:=Node3D.new();root.add_child(node);var mats:Array=[];var refs:Array=[];var objects:Array=[];var bounds:AABB;var first:=true;var tris:=0
        for b in bodies:
            var pos:=PackedVector3Array();var normals:=PackedVector3Array();var uv:=PackedVector2Array();var uv2:=PackedVector2Array()
            for i in range(int(b.p.size()/3)):
                pos.append(Vector3(b.p[3*i],b.p[3*i+1],b.p[3*i+2]));normals.append(Vector3(b.n[3*i],b.n[3*i+1],b.n[3*i+2]));uv.append(Vector2(b.uv[2*i],b.uv[2*i+1]));uv2.append(Vector2(b.uv2[2*i],b.uv2[2*i+1]))
            var a:Array=[];a.resize(Mesh.ARRAY_MAX);a[Mesh.ARRAY_VERTEX]=pos;a[Mesh.ARRAY_NORMAL]=normals;a[Mesh.ARRAY_TANGENT]=PackedFloat32Array(b.t);a[Mesh.ARRAY_TEX_UV]=uv;a[Mesh.ARRAY_TEX_UV2]=uv2
            var mesh:=ArrayMesh.new();mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a);tris+=int(pos.size()/3)
            var mat:=ShaderMaterial.new();mat.shader=shader;mat.set_shader_parameter("layer",float(b.layer));var key:String="%dx%d"%[int(b.shape[0]),int(b.shape[1])]
            var ref:=ShaderMaterial.new();ref.shader=reference_shader
            for i in range(5):
                ref.set_shader_parameter("old_"+NAMES[i],old[i])
                for mip in range(3):mat.set_shader_parameter(NAMES[i]+str(mip),textures[key][i*3+mip])
            var obj:=MeshInstance3D.new();obj.mesh=mesh;obj.material_override=mat;node.add_child(obj);mats.append(mat);refs.append(ref);objects.append(obj)
            bounds=mesh.get_aabb() if first else bounds.merge(mesh.get_aabb());first=false
        for scale in [1.0,2.0,4.0]:
            cam.size=bounds.size.z*0.9*scale;cam.position=bounds.get_center()+Vector3(6,4.5,-7);cam.look_at(bounds.get_center())
            for mode in ["mask","old","hybrid"]:
                for j in range(mats.size()):
                    var active:ShaderMaterial=mats[j] if mode=="hybrid" else refs[j]
                    active.set_shader_parameter("mask_mode",mode=="mask");objects[j].material_override=active
                for i in range(4):await process_frame
                await RenderingServer.frame_post_draw
                var img:=root.get_texture().get_image()
                if img==null or img.save_png(args[1].path_join(pair+"-"+str(scale)+"-"+mode+".png"))!=OK:quit(6);return
        print("AGL_HYBRID_NATIVE ",JSON.stringify({"pair":pair,"layer_maps":count,"verified_bytes":verified,"body_triangles":tris,"batches":bodies.size(),"scope":"local Chassis/BodyShell geometry, explicit separate mip arrays 0-2"}))
        node.queue_free();await process_frame;await process_frame
    quit()
