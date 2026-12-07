extends SceneTree
const CODE = """
shader_type canvas_item;
uniform sampler2DArray layers : filter_linear_mipmap, repeat_disable;
uniform sampler2D atlas : filter_linear_mipmap, repeat_disable;
uniform float lod = 0.0;
uniform bool array_mode = true;
void fragment(){
    float layer = UV.x < 0.5 ? 0.0 : 1.0;
    vec2 local_uv=vec2(fract(UV.x*2.0),UV.y);
    COLOR=array_mode ? textureLod(layers,vec3(local_uv,layer),lod) : textureLod(atlas,UV,lod);
}
"""
func _initialize() -> void:
    run.call_deferred()
func run() -> void:
    root.size=Vector2i(256,128)
    var images:Array[Image]=[]
    var atlas:=Image.create(128,64,false,Image.FORMAT_RGBA8)
    for i in range(2):
        var image:=Image.create(64,64,false,Image.FORMAT_RGBA8)
        image.fill(Color.RED if i==0 else Color.GREEN)
        atlas.blit_rect(image,Rect2i(0,0,64,64),Vector2i(i*64,0))
        if image.generate_mipmaps()!=OK:
            quit(2);return
        images.append(image)
    if atlas.generate_mipmaps()!=OK:
        quit(3);return
    var layers:=Texture2DArray.new()
    if layers.create_from_images(images)!=OK or layers.get_layers()!=2 or not layers.has_mipmaps():
        quit(4);return
    for i in range(2):
        var readback:=layers.get_layer_data(i)
        if readback==null or readback.get_data()!=images[i].get_data():
            quit(5);return
    var shader:=Shader.new();shader.code=CODE
    var material:=ShaderMaterial.new();material.shader=shader
    material.set_shader_parameter("layers",layers)
    material.set_shader_parameter("atlas",ImageTexture.create_from_image(atlas))
    var rect:=ColorRect.new();rect.size=Vector2(256,128);rect.material=material;root.add_child(rect)
    var path:=OS.get_cmdline_user_args()[0]
    for mode in [true,false]:
        material.set_shader_parameter("array_mode",mode)
        for lod in [0.0,1.5,4.5,6.0,7.0]:
            material.set_shader_parameter("lod",lod)
            for i in range(4):await process_frame
            await RenderingServer.frame_post_draw
            var img:=root.get_texture().get_image()
            if img==null or img.get_size()!=Vector2i(256,128) or img.save_png(path.path_join(("array" if mode else "atlas")+"_"+str(lod)+".png"))!=OK:
                quit(6);return
    print("AGL_ARRAY_NATIVE PASS layers=2 extent=64 mipmaps=true")
    quit(0)
