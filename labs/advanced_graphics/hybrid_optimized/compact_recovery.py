"""Build the exact REV6 compact recovery scene from pinned directional sources."""
from pathlib import Path
from directional_tail import prepare_native as directional_native

def replace_once(s,a,b):
    if s.count(a)!=1:raise ValueError("unexpected source "+a[:60])
    return s.replace(a,b,1)

def prepare_native(source,dest):
    source,dest=Path(source),Path(dest)
    directional_native(source,dest)
    s=(dest/"directional_tail.gdshader").read_text()
    s=replace_once(s,"uniform sampler2D tail_lookup : filter_nearest, repeat_disable;","uniform sampler2D tail_lookup : filter_nearest, repeat_disable;\nuniform sampler2D recovery_color : source_color, filter_linear_mipmap_anisotropic, repeat_disable;")
    s=replace_once(s,"        // Keep the qualified path","        tc=textureGrad(recovery_color,original_uv,dx,dy).rgb;\n        // Keep the qualified path")
    (dest/"compact_color.gdshader").write_text(s)
    s=(dest/"directional_scene.gd").read_text()
    s=replace_once(s,"res://directional_tail.gdshader","res://compact_color.gdshader")
    s=replace_once(s,"if args.size()!=4","if args.size()!=5")
    s=replace_once(s,"    var diagnostic:=",COLOR_LOAD+"    var diagnostic:=")
    s=replace_once(s,"            for k in bank:mat.set_shader_parameter(k,bank[k])","            for k in bank:mat.set_shader_parameter(k,bank[k])\n            mat.set_shader_parameter(\"recovery_color\",color_texture)")
    s=s.replace("AGL033R5_GRID","AGL033R6C_GRID").replace("AGL033R5_FULL_SCENE","AGL033R6C_FULL_SCENE")
    (dest/"compact512_scene.gd").write_text(s)

COLOR_LOAD="""    var albedo:=Image.load_from_file(args[4].path_join("albedo.png"))
    if albedo==null or albedo.get_size()!=Vector2i(2048,2048) or albedo.generate_mipmaps(false)!=OK:quit(20);return
    var data:=albedo.get_data().slice(albedo.get_mipmap_offset(2))
    var mip:=Image.create_from_data(512,512,true,Image.FORMAT_RGBA8,data)
    if mip==null or mip.get_data()!=data:quit(21);return
    var color_texture:=ImageTexture.create_from_image(mip)
    if color_texture.get_image().get_data()!=data:quit(22);return
    print("AGL033R6_COMPACT_COLOR_BYTES ",data.size())
"""
