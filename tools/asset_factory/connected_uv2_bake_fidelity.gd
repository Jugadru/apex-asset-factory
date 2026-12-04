extends SceneTree
# Diagnostic channel-only sampling, not a replacement for lit PBR A/B.
const CODE = """
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;
uniform sampler2D color_map : source_color, filter_linear, repeat_enable;
uniform sampler2D data_map : filter_linear, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float scalar = 1.0;
uniform int channel = 0;
uniform bool baked = false;
void fragment() {
    vec2 uv = baked ? UV2 : UV;
    if (channel == 0) {
        ALBEDO = vec3(1.0);
    } else if (channel == 1) {
        ALBEDO = textureLod(color_map, uv, 0.0).rgb * tint.rgb;
    } else {
        vec3 data = textureLod(data_map, uv, 0.0).rgb;
        ALBEDO = vec3((baked ? data.r : (channel == 2 ? data.g : data.b)) * scalar);
    }
}
"""
const CHANNELS = ["mask","albedo","roughness","metallic"]
var entries: Array = []
var baked_maps := {}
var shader := Shader.new()

func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 3 or args[0] not in ["reference","baked"]:
        quit(2)
        return
    var use_baked := args[0] == "baked"
    root.mesh_lod_threshold = 0.0
    var packed := load("res://asset.glb") as PackedScene
    if packed == null:
        quit(3)
        return
    var car := packed.instantiate() as Node3D
    if car == null:
        quit(3)
        return
    root.add_child(car)
    var bounds: AABB
    var first := true
    shader.code = CODE
    if use_baked:
        for channel in ["albedo","roughness","metallic"]:
            var img := Image.load_from_file(args[1].path_join(channel + ".png"))
            if img == null or img.is_empty() or img.get_size() != Vector2i(2048,2048):
                quit(4)
                return
            baked_maps[channel] = ImageTexture.create_from_image(img)
    for node in car.find_children("*","MeshInstance3D",true,false):
        var part := node as MeshInstance3D
        if part.mesh == null:
            quit(5)
            return
        var box := part.global_transform * part.get_aabb()
        bounds = box if first else bounds.merge(box)
        first = false
        for i in range(part.mesh.get_surface_count()):
            var src := part.get_active_material(i) as BaseMaterial3D
            if src == null or src.albedo_texture == null or src.roughness_texture == null or src.metallic_texture == null:
                quit(6)
                return
            if src.roughness_texture_channel != BaseMaterial3D.TEXTURE_CHANNEL_GREEN or src.metallic_texture_channel != BaseMaterial3D.TEXTURE_CHANNEL_BLUE or not src.uv1_scale.is_equal_approx(Vector3.ONE) or not src.uv1_offset.is_equal_approx(Vector3.ZERO) or src.uv1_triplanar:
                quit(7)
                return
            var arrays := part.mesh.surface_get_arrays(i)
            var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
            if uv.is_empty() or uv.size() != arrays[Mesh.ARRAY_VERTEX].size():
                quit(8)
                return
            var mat := ShaderMaterial.new()
            mat.shader = shader
            mat.set_shader_parameter("baked",use_baked)
            part.set_surface_override_material(i,mat)
            entries.append({"source":src,"probe":mat})
    if entries.is_empty() or bounds.size.z <= 0.0:
        quit(9)
        return
    var env := WorldEnvironment.new()
    env.environment = Environment.new()
    env.environment.background_mode = Environment.BG_COLOR
    env.environment.background_color = Color.BLACK
    root.add_child(env)
    var cam := Camera3D.new()
    root.add_child(cam)
    cam.projection = Camera3D.PROJECTION_ORTHOGONAL
    cam.size = bounds.size.z * .9
    cam.current = true
    var offsets := [Vector3(6,4.5,-7),Vector3(-6,4.5,7)]
    for view in range(offsets.size()):
        cam.position = bounds.get_center() + offsets[view]
        cam.look_at(bounds.get_center())
        for idx in range(CHANNELS.size()):
            for entry in entries:
                var src: BaseMaterial3D = entry["source"]
                var mat: ShaderMaterial = entry["probe"]
                mat.set_shader_parameter("channel",idx)
                mat.set_shader_parameter("color_map",baked_maps["albedo"] if use_baked else src.albedo_texture)
                mat.set_shader_parameter("tint",Color.WHITE if use_baked else src.albedo_color)
                var tex: Texture2D = src.roughness_texture if idx!=3 else src.metallic_texture
                if use_baked:
                    tex = baked_maps["metallic" if idx==3 else "roughness"]
                mat.set_shader_parameter("data_map",tex)
                mat.set_shader_parameter("scalar",1.0 if use_baked else (src.metallic if idx==3 else src.roughness))
            for frame in range(4):
                await process_frame
            await RenderingServer.frame_post_draw
            var img := root.get_texture().get_image()
            if img == null or img.get_size()!=Vector2i(960,540) or img.save_png(args[2].path_join("v%d-%s.png" % [view,CHANNELS[idx]])) != OK:
                quit(10)
                return
    print("APEX_BAKE_FIDELITY ",JSON.stringify({"views":2,"channels":4,"surfaces":entries.size(),"route":args[0]}))
    quit(0)
