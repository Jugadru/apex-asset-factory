extends SceneTree
# Diagnostic normal directions, not the production material/shading path.
const CODE = """
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;
uniform sampler2D normal_tex : filter_linear_mipmap, repeat_enable;
uniform bool baked = false;
uniform int mode = 0;
void fragment() {
    vec2 uv = baked ? UV2 : UV;
    vec3 n = normalize(NORMAL);
    vec3 t = normalize(TANGENT - n * dot(n,TANGENT));
    vec3 b = normalize(BINORMAL - n * dot(n,BINORMAL) - t * dot(t,BINORMAL));
    if (mode == 0) {
        ALBEDO = vec3(1.0);
    } else if (mode == 1) {
        ALBEDO = n * 0.5 + 0.5;
    } else {
        vec2 xy = (mode == 2 ? textureLod(normal_tex,uv,0.0).xy : texture(normal_tex,uv).xy) * 2.0 - 1.0;
        vec3 v = normalize(vec3(xy,sqrt(max(0.0,1.0-dot(xy,xy)))));
        ALBEDO = normalize(t*v.x + b*v.y + n*v.z) * 0.5 + 0.5;
    }
}
"""
const MODES = ["mask","flat","base","mip"]
var probes: Array[ShaderMaterial] = []
var shader := Shader.new()

func _initialize() -> void:
    run.call_deferred()

func same(a: Variant,b: Variant) -> bool:
    return var_to_bytes(a) == var_to_bytes(b)

func uv2_tangent_arrays(mesh: Mesh, surface: int) -> Array:
    var original := mesh.surface_get_arrays(surface)
    var uv2: PackedVector2Array = original[Mesh.ARRAY_TEX_UV2]
    var vertices: PackedVector3Array = original[Mesh.ARRAY_VERTEX]
    if uv2.size()!=vertices.size() or vertices.is_empty():
        return []
    var normals: PackedVector3Array = original[Mesh.ARRAY_NORMAL]
    var ids: PackedInt32Array = original[Mesh.ARRAY_INDEX]
    if normals.size()!=vertices.size() or ids.is_empty() or ids.size()%3!=0:
        push_error("UV2 tangent input cardinality at surface "+str(surface))
        return []
    # Feed the decoded native arrays directly into MikkTSpace through
    # SurfaceTool. Avoid the extra ArrayMesh pack/unpack in the old route.
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in range(vertices.size()):
        st.set_normal(normals[i])
        st.set_uv(uv2[i])
        st.set_uv2(uv2[i])
        st.add_vertex(vertices[i])
    for index in ids:
        if index<0 or index>=vertices.size():
            push_error("UV2 tangent index out of bounds")
            return []
        st.add_index(index)
    st.generate_tangents()
    var generated := st.commit_to_arrays()
    var staging := original.duplicate(true)
    staging[Mesh.ARRAY_TEX_UV]=uv2
    # No vertex reorder, tolerance or substitution of a modified normal.
    for key in [Mesh.ARRAY_VERTEX,Mesh.ARRAY_NORMAL,Mesh.ARRAY_TEX_UV,Mesh.ARRAY_TEX_UV2,Mesh.ARRAY_INDEX]:
        if not same(staging[key],generated[key]):
            push_error("direct UV2 tangent input drift slot="+str(key)+" surface="+str(surface)+" before="+str(staging[key].size())+" after="+str(generated[key].size() if generated[key]!=null else -1))
            return []
    var tangents: PackedFloat32Array = generated[Mesh.ARRAY_TANGENT]
    if tangents.size()!=4*vertices.size():
        push_error("UV2 tangent count drift at surface "+str(surface))
        return []
    for i in range(0,tangents.size(),4):
        var t := Vector3(tangents[i],tangents[i+1],tangents[i+2])
        if not t.is_finite() or absf(t.length()-1.0)>0.002 or absf(absf(tangents[i+3])-1.0)>0.00001:
            push_error("invalid generated UV2 tangent at surface "+str(surface)+" vertex="+str(i/4))
            return []
    original[Mesh.ARRAY_TANGENT]=tangents
    return original

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=3 or args[0] not in ["reference","baseline","proxy"]:
        quit(2)
        return
    var baked := args[0]!="reference"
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
    for item in car.find_children("*","MeshInstance3D",true,false):
        var part := item as MeshInstance3D
        var original := part.mesh as ArrayMesh
        if original==null or original.get_blend_shape_count()!=0:
            quit(5)
            return
        var box := part.global_transform * part.get_aabb()
        bounds=box if first else bounds.merge(box)
        first=false
        var replacement:=ArrayMesh.new()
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
            if baked:
                var updated:=uv2_tangent_arrays(original,i)
                if updated.is_empty():
                    push_error("UV2 tangent generation reordered or changed native geometry")
                    quit(9)
                    return
                replacement.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,updated)
                var readback:=replacement.surface_get_arrays(i)
                for k in range(Mesh.ARRAY_MAX):
                    if k!=Mesh.ARRAY_TANGENT and not same(arrays[k],readback[k]):
                        push_error("non-tangent attribute readback drift at slot "+str(k))
                        quit(10)
                        return
                if not same(arrays[Mesh.ARRAY_TANGENT],readback[Mesh.ARRAY_TANGENT]):
                    changed_tangent_surfaces+=1
            var mat:=ShaderMaterial.new()
            mat.shader=shader
            mat.set_shader_parameter("baked",baked)
            mat.set_shader_parameter("normal_tex",atlas if baked else src.normal_texture)
            overrides.append(mat)
            surface_count+=1
        if baked:
            part.mesh=replacement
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
    print("APEX_NORMAL_RUNTIME ",JSON.stringify({"route":args[0],"surfaces":surface_count,"triangles":triangle_count,
        "views":3,"modes":4,"changed_tangent_surfaces":changed_tangent_surfaces}))
    quit(0)
