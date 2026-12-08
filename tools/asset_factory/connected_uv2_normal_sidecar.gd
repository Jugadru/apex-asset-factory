extends SceneTree
# Diagnostic normal directions, not the production material/shading path.
const CODE = """
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;
uniform sampler2D normal_tex : filter_linear_mipmap, repeat_enable;
uniform bool baked = false;
uniform bool external_frame = false;
uniform bool packed_calibration = false;
uniform sampler2D frame_tex : filter_nearest, repeat_disable;
// Match the native Compatibility decoder for the uncompressed-attribute
// layout (octahedral tangent UNORM16, handedness in the second component).
vec3 unpack_oct(vec2 p) {
    vec3 v = vec3(p,1.0-abs(p.x)-abs(p.y));
    v.xy -= max(-v.z,0.0)*sign(v.xy);
    return normalize(v);
}
void vertex() {
    if (external_frame) {
        ivec2 sz = textureSize(frame_tex,0);
        vec4 f = texelFetch(frame_tex,ivec2(VERTEX_ID % sz.x,VERTEX_ID / sz.x),0);
        if (packed_calibration) {
            vec2 oct = f.xy * 2.0 - 1.0;
            TANGENT = unpack_oct(vec2(oct.x,abs(oct.y)*2.0-1.0));
            BINORMAL = normalize(cross(NORMAL,TANGENT)*sign(oct.y));
        } else {
            TANGENT = f.xyz;
            BINORMAL = cross(NORMAL,TANGENT) * f.w;
        }
    }
}
uniform int mode = 0;
void fragment() {
    vec2 uv = baked ? UV2 : UV;
    vec3 n = normalize(NORMAL);
    vec3 t = TANGENT;
    vec3 b = BINORMAL;
    if (mode == 0) {
        ALBEDO = vec3(1.0);
    } else if (mode == 1) {
        ALBEDO = n * 0.5 + 0.5;
    } else {
        vec3 sample_rgb = (mode == 2 || mode == 4 ? textureLod(normal_tex,uv,0.0).rgb : texture(normal_tex,uv).rgb) * 2.0 - 1.0;
        if (mode == 2 || mode == 3 || !baked) {
            sample_rgb.z = sqrt(max(0.0,1.0-dot(sample_rgb.xy,sample_rgb.xy)));
        }
        ALBEDO = normalize(t*sample_rgb.x + b*sample_rgb.y + NORMAL*sample_rgb.z) * 0.5 + 0.5;
    }
}
"""
const MODES = ["mask","flat","base","mip","rgb-base","rgb-mip"]
var probes: Array[ShaderMaterial] = []
var shader := Shader.new()

func _initialize() -> void:
    run.call_deferred()

func same(a: Variant,b: Variant) -> bool:
    return var_to_bytes(a) == var_to_bytes(b)

func corner_frames(arrays: Array) -> PackedFloat32Array:
    var positions: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
    var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
    var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
    var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
    if normals.size()!=positions.size() or uv.size()!=positions.size() or ids.is_empty() or ids.size()%3!=0:
        return PackedFloat32Array()
    # MikkTSpace returns one frame per face corner. Do not let an indexed
    # SurfaceTool overwrite conflicting frames at a shared vertex.
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var expected_p := PackedVector3Array()
    var expected_n := PackedVector3Array()
    var expected_uv := PackedVector2Array()
    for i in ids:
        if i<0 or i>=positions.size():
            return PackedFloat32Array()
        st.set_normal(normals[i])
        st.set_uv(uv[i])
        st.add_vertex(positions[i])
        expected_p.append(positions[i])
        expected_n.append(normals[i])
        expected_uv.append(uv[i])
    st.generate_tangents()
    var generated := st.commit_to_arrays()
    if not same(generated[Mesh.ARRAY_VERTEX],expected_p) or not same(generated[Mesh.ARRAY_NORMAL],expected_n) or not same(generated[Mesh.ARRAY_TEX_UV],expected_uv):
        push_error("corner tangent input drift")
        return PackedFloat32Array()
    var frames: PackedFloat32Array = generated[Mesh.ARRAY_TANGENT]
    if frames.size()!=ids.size()*4:
        return PackedFloat32Array()
    var result := PackedFloat32Array()
    result.resize(positions.size()*4)
    var used := PackedByteArray()
    used.resize(positions.size())
    for corner in range(ids.size()):
        var i := ids[corner]
        var offset := corner*4
        var dest := i*4
        var t := Vector3(frames[offset],frames[offset+1],frames[offset+2])
        if not t.is_finite() or absf(t.length()-1.0)>0.002 or absf(absf(frames[offset+3])-1.0)>0.00001:
            push_error("invalid corner tangent "+str(corner))
            return PackedFloat32Array()
        if used[i]:
            for k in range(4):
                if result[dest+k]!=frames[offset+k]:
                    push_error("shared vertex has incompatible UV2 corner frames vertex="+str(i))
                    return PackedFloat32Array()
        else:
            for k in range(4):
                result[dest+k]=frames[offset+k]
            used[i]=1
    if used.count(0)!=0:
        push_error("unreferenced vertex in native tangent input")
        return PackedFloat32Array()
    return result

func frame_texture(frames: PackedFloat32Array) -> ImageTexture:
    var count := int(frames.size()/4)
    if count<=0 or frames.size()%4!=0:
        return null
    var width := mini(1024,count)
    var height := ceili(float(count)/float(width))
    if height>1024:
        return null
    var bytes := frames.to_byte_array()
    bytes.resize(width*height*16)
    var image := Image.create_from_data(width,height,false,Image.FORMAT_RGBAF,bytes)
    if image==null or image.get_data()!=bytes:
        return null
    return ImageTexture.create_from_image(image)

func packed_frames(raw: Dictionary, arrays: Array) -> PackedFloat32Array:
    var fmt: int = raw["format"]
    var count: int = raw["vertex_count"]
    var data: PackedByteArray = raw["vertex_data"]
    # Reject unsupported packed axis/angle representation, rather than
    # treating arbitrary bytes as separate octahedral tangent components.
    if fmt & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES or count<=0 or count!=arrays[Mesh.ARRAY_VERTEX].size():
        push_error("unsupported native tangent packing")
        return PackedFloat32Array()
    var stride := RenderingServer.mesh_surface_get_format_normal_tangent_stride(fmt,count)
    var offset := RenderingServer.mesh_surface_get_format_offset(fmt,count,Mesh.ARRAY_TANGENT)
    if stride!=8 or offset<0 or offset+(count-1)*stride+4>data.size():
        push_error("unexpected native tangent buffer layout")
        return PackedFloat32Array()
    var frames := PackedFloat32Array()
    frames.resize(count*4)
    for i in range(count):
        var at := offset+i*stride
        var x := data.decode_u16(at)
        var y := data.decode_u16(at+2)
        if x==0 and y==65535:
            push_error("reserved compressed tangent encoding")
            return PackedFloat32Array()
        frames[i*4]=float(x)/65535.0
        frames[i*4+1]=float(y)/65535.0
        frames[i*4+2]=0.0
        frames[i*4+3]=1.0
    return frames

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=3 or args[0] not in ["reference","calibration","decoded-calibration","baseline","proxy"]:
        quit(2)
        return
    var baked := args[0] in ["baseline","proxy"]
    var external := args[0]!="reference"
    root.mesh_lod_threshold=0.0
    var packed := load("res://asset.glb") as PackedScene
    if packed==null:
        quit(3)
        return
    var car := packed.instantiate() as Node3D
    if car==null:
        quit(3)
        return
    root.add_child(car)
    var atlas: ImageTexture
    if baked:
        var img := Image.load_from_file(args[1])
        if img==null or img.is_empty() or img.get_size()!=Vector2i(2048,2048):
            quit(4)
            return
        if img.generate_mipmaps(true)!=OK:
            quit(4)
            return
        atlas=ImageTexture.create_from_image(img)
    shader.code=CODE
    var bounds: AABB
    var first := true
    var surface_count:=0
    var triangle_count:=0
    var changed_tangent_surfaces:=0
    var checks: Array = []
    for item in car.find_children("*","MeshInstance3D",true,false):
        var part := item as MeshInstance3D
        var original := part.mesh as ArrayMesh
        if original==null or original.get_blend_shape_count()!=0:
            quit(5)
            return
        var box := part.global_transform * part.get_aabb()
        bounds=box if first else bounds.merge(box)
        first=false
        var overrides: Array[ShaderMaterial]=[]
        for i in range(original.get_surface_count()):
            var src := part.get_active_material(i) as BaseMaterial3D
            if src==null or not src.normal_enabled or src.normal_texture==null or not is_equal_approx(src.normal_scale,1.0) or src.uv1_triplanar or not src.uv1_scale.is_equal_approx(Vector3.ONE) or not src.uv1_offset.is_equal_approx(Vector3.ZERO):
                quit(6)
                return
            var raw:=RenderingServer.mesh_get_surface(original.get_rid(),i)
            if original.surface_get_primitive_type(i)!=Mesh.PRIMITIVE_TRIANGLES or not raw.get("lods",[]).is_empty():
                quit(7)
                return
            var arrays:=original.surface_get_arrays(i)
            var ids: PackedInt32Array=arrays[Mesh.ARRAY_INDEX]
            var vertices: PackedVector3Array=arrays[Mesh.ARRAY_VERTEX]
            if ids.is_empty() or ids.size()%3!=0 or arrays[Mesh.ARRAY_TANGENT].size()!=vertices.size()*4:
                quit(8)
                return
            triangle_count+=int(ids.size()/3.0)
            var sidecar: ImageTexture
            if external:
                var frames: PackedFloat32Array
                if baked:
                    frames=corner_frames(arrays)
                elif args[0]=="calibration":
                    frames=packed_frames(raw,arrays)
                else:
                    frames=arrays[Mesh.ARRAY_TANGENT]
                sidecar=frame_texture(frames)
                if sidecar==null:
                    push_error("sidecar frame generation failed: "+part.name+" surface="+str(i))
                    quit(9)
                    return
                if baked and not same(frames,arrays[Mesh.ARRAY_TANGENT]):
                    changed_tangent_surfaces+=1
            checks.append({"mesh":original,"surface":i,"arrays":var_to_bytes(arrays),"raw":var_to_bytes(raw)})
            var mat:=ShaderMaterial.new()
            mat.shader=shader
            mat.set_shader_parameter("baked",baked)
            mat.set_shader_parameter("external_frame",external)
            mat.set_shader_parameter("packed_calibration",args[0]=="calibration")
            if external:
                mat.set_shader_parameter("frame_tex",sidecar)
            mat.set_shader_parameter("normal_tex",atlas if baked else src.normal_texture)
            overrides.append(mat)
            surface_count+=1
        for i in range(overrides.size()):
            part.set_surface_override_material(i,overrides[i])
            probes.append(overrides[i])
    if surface_count==0 or bounds.size.z<=0.0 or (baked and changed_tangent_surfaces==0):
        quit(11)
        return
    var env:=WorldEnvironment.new()
    env.environment=Environment.new()
    env.environment.background_mode=Environment.BG_COLOR
    env.environment.background_color=Color.BLACK
    root.add_child(env)
    var cam:=Camera3D.new()
    root.add_child(cam)
    cam.projection=Camera3D.PROJECTION_ORTHOGONAL
    cam.size=bounds.size.z*.9
    cam.current=true
    var offsets:=[Vector3(6,4.5,-7),Vector3(-6,4.5,7),Vector3(7,8,1)]
    for view in range(offsets.size()):
        cam.position=bounds.get_center()+offsets[view]
        cam.look_at(bounds.get_center())
        for mode in range(MODES.size()):
            for mat in probes:
                mat.set_shader_parameter("mode",mode)
            for frame in range(4):
                await process_frame
            await RenderingServer.frame_post_draw
            var image:=root.get_texture().get_image()
            if image==null or image.get_size()!=Vector2i(960,540) or image.save_png(args[2].path_join("v%d-%s.png" % [view,MODES[mode]]))!=OK:
                quit(12)
                return
    for check in checks:
        var mesh: ArrayMesh=check["mesh"]
        var i: int=check["surface"]
        if var_to_bytes(mesh.surface_get_arrays(i))!=check["arrays"] or var_to_bytes(RenderingServer.mesh_get_surface(mesh.get_rid(),i))!=check["raw"]:
            push_error("original mesh buffer mutation")
            quit(13)
            return
    print("APEX_NORMAL_SIDECAR ",JSON.stringify({"route":args[0],"surfaces":surface_count,"triangles":triangle_count,
        "views":3,"modes":6,"changed_tangent_surfaces":changed_tangent_surfaces,"mesh_unchanged":true}))
    quit(0)
