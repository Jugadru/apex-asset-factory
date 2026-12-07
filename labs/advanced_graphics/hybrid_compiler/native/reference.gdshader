shader_type spatial;
render_mode cull_disabled, fog_disabled;
uniform sampler2D old_col : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D old_rough : filter_linear_mipmap, repeat_disable;
uniform sampler2D old_metal : filter_linear_mipmap, repeat_disable;
uniform sampler2D old_ao : filter_linear_mipmap, repeat_disable;
uniform sampler2D old_nor : filter_linear_mipmap, repeat_disable;
uniform bool mask_mode=false;
uniform bool base_only=false;
void fragment(){
    if(mask_mode){ALBEDO=vec3(0.0);EMISSION=vec3(1.0);ROUGHNESS=1.0;METALLIC=0.0;SPECULAR=0.0;}
    else {
        vec2 uv=UV;
        vec2 extent=vec2(textureSize(old_col,0));
        vec2 px=uv*extent;
        float rho=max(length(dFdx(px)),length(dFdy(px)));
        float lod=base_only?0.0:clamp(log2(max(rho,0.000001)),0.0,2.0);
        
        ALBEDO=textureLod(old_col,uv,lod).rgb;
        ROUGHNESS=textureLod(old_rough,uv,lod).r;
        METALLIC=textureLod(old_metal,uv,lod).r;
        AO=textureLod(old_ao,uv,lod).r;
        vec3 n=normalize((textureLod(old_nor,uv,lod).rgb)*2.0-1.0);
        NORMAL=normalize(TANGENT*n.x+BINORMAL*n.y+NORMAL*n.z);
    }
}
