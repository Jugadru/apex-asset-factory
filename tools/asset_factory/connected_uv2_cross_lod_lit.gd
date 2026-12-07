extends "res://connected_uv2_normal_sidecar.gd"
# Lit PBR base-mip comparison on identical target geometry, using the same
# UV2 Mikk corner frame path for both target self-bake and transferred maps.
const PBR_CODE = """
shader_type spatial;
render_mode cull_disabled, fog_disabled;
uniform sampler2D frame_tex : filter_nearest, repeat_disable;
uniform sampler2D albedo_tex : source_color, filter_linear, repeat_disable;
uniform sampler2D roughness_tex : filter_linear, repeat_disable;
uniform sampler2D metallic_tex : filter_linear, repeat_disable;
uniform sampler2D ao_tex : filter_linear, repeat_disable;
uniform sampler2D normal_tex : filter_linear, repeat_disable;
uniform bool mask_mode = false;
void vertex() {
    ivec2 sz=textureSize(frame_tex,0);
    vec4 f=texelFetch(frame_tex,ivec2(VERTEX_ID % sz.x,VERTEX_ID / sz.x),0);
    TANGENT=f.xyz;
    BINORMAL=cross(NORMAL,TANGENT)*f.w;
}
void fragment() {
    if (mask_mode) {
        ALBEDO=vec3(0.0); EMISSION=vec3(1.0);
        ROUGHNESS=1.0; METALLIC=0.0; SPECULAR=0.0;
    } else {
        ALBEDO=textureLod(albedo_tex,UV2,0.0).rgb;
        ROUGHNESS=textureLod(roughness_tex,UV2,0.0).r;
        METALLIC=textureLod(metallic_tex,UV2,0.0).r;
        AO=textureLod(ao_tex,UV2,0.0).r;
        vec3 v=normalize(textureLod(normal_tex,UV2,0.0).rgb*2.0-1.0);
        NORMAL=normalize(TANGENT*v.x+BINORMAL*v.y+NORMAL*v.z);
    }
}
"""
func run() -> void:
    var args:=OS.get_cmdline_user_args()
    if args.size()!=6:
        quit(2)
        return
    var maps: Dictionary={}
    for i in range(5):
        var image:=Image.load_from_file(args[i])
        if image==null or image.is_empty() or image.get_size()!=Vector2i(2048,2048):
            quit(3)
            return
        maps[["albedo","roughness","metallic","ao","normal"][i]]=ImageTexture.create_from_image(image)
    var packed:=load("res://asset.glb") as PackedScene
    if packed==null:
        quit(4)
        return
    var car:=packed.instantiate() as Node3D
    root.add_child(car)
    root.mesh_lod_threshold=0.0
    var bounds:AABB
    var first:=true
    var surfaces:=0
    var triangles:=0
    var checks:Array=[]
    var frame_rows:Array=[]
    shader.code=PBR_CODE
    for item in car.find_children("*","MeshInstance3D",true,false):
        var part:=item as MeshInstance3D
        var mesh:=part.mesh as ArrayMesh
        if mesh==null:
            quit(5)
            return
        var box:=part.global_transform*part.get_aabb()
        bounds=box if first else bounds.merge(box)
        first=false
        for i in range(mesh.get_surface_count()):
            var arrays:=mesh.surface_get_arrays(i)
            var tangent_frames:=corner_frames(arrays)
            var f:=frame_texture(tangent_frames)
            if f==null:
                quit(6)
                return
            if args[5].get_file()=="self-a":
                var pos:Array=[]
                var ns:Array=[]
                var uv_data:Array=[]
                for v:Vector3 in arrays[Mesh.ARRAY_VERTEX]:
                    pos.append_array([v.x,v.y,v.z])
                for v:Vector3 in arrays[Mesh.ARRAY_NORMAL]:
                    ns.append_array([v.x,v.y,v.z])
                for v:Vector2 in arrays[Mesh.ARRAY_TEX_UV2]:
                    uv_data.append_array([v.x,v.y])
                frame_rows.append({"component":str(part.name),"surface":i,"p":pos,"n":ns,"uv":uv_data,"ids":Array(arrays[Mesh.ARRAY_INDEX]),"frames":Array(tangent_frames)})
            var mat:=ShaderMaterial.new()
            mat.shader=shader
            mat.set_shader_parameter("frame_tex",f)
            for k in maps:
                mat.set_shader_parameter(k+"_tex",maps[k])
            part.set_surface_override_material(i,mat)
            probes.append(mat)
            surfaces+=1
            triangles+=int(arrays[Mesh.ARRAY_INDEX].size()/3.0)
            checks.append([mesh,i,var_to_bytes(arrays)])
    if first or surfaces==0:
        quit(7)
        return
    var env:=WorldEnvironment.new()
    env.environment=Environment.new()
    env.environment.background_mode=Environment.BG_COLOR
    env.environment.background_color=Color.BLACK
    env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.environment.ambient_light_color=Color(0.8,0.84,1.0)
    env.environment.ambient_light_energy=0.45
    root.add_child(env)
    var light:=DirectionalLight3D.new()
    light.rotation_degrees=Vector3(-45,-35,0)
    light.light_energy=1.5
    root.add_child(light)
    var fill:=DirectionalLight3D.new()
    fill.rotation_degrees=Vector3(-25,145,0)
    fill.light_energy=0.55
    root.add_child(fill)
    var cam:=Camera3D.new()
    root.add_child(cam)
    cam.projection=Camera3D.PROJECTION_ORTHOGONAL
    cam.size=bounds.size.z*.9
    cam.current=true
    var offsets=[Vector3(6,4.5,-7),Vector3(-6,4.5,7),Vector3(7,8,1)]
    for v in range(offsets.size()):
        cam.position=bounds.get_center()+offsets[v]
        cam.look_at(bounds.get_center())
        for mode in ["mask","lit"]:
            for mat in probes:
                mat.set_shader_parameter("mask_mode",mode=="mask")
            for frame in range(4):
                await process_frame
            await RenderingServer.frame_post_draw
            var img:=root.get_texture().get_image()
            if img==null or img.get_size()!=Vector2i(960,540) or img.save_png(args[5].path_join("v%d-%s.png"%[v,mode]))!=OK:
                quit(8)
                return
    for check in checks:
        if var_to_bytes(check[0].surface_get_arrays(check[1]))!=check[2]:
            quit(9)
            return
    if args[5].get_file()=="self-a":
        var file:=FileAccess.open(args[5].path_join("frame-audit.json"),FileAccess.WRITE)
        if file==null:
            quit(10)
            return
        file.store_string(JSON.stringify(frame_rows,"",true,true))
        file.close()
    print("APEX_CROSS_LOD_LIT ",JSON.stringify({"status":"PASS","triangles":triangles,"surfaces":surfaces,"views":3,"mip":0}))
    quit(0)
