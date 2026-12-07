shader_type spatial;
render_mode cull_disabled, fog_disabled;
uniform sampler2DArray col0 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray col1 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray col2 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray rough0 : filter_linear, repeat_disable;
uniform sampler2DArray rough1 : filter_linear, repeat_disable;
uniform sampler2DArray rough2 : filter_linear, repeat_disable;
uniform sampler2DArray metal0 : filter_linear, repeat_disable;
uniform sampler2DArray metal1 : filter_linear, repeat_disable;
uniform sampler2DArray metal2 : filter_linear, repeat_disable;
uniform sampler2DArray ao0 : filter_linear, repeat_disable;
uniform sampler2DArray ao1 : filter_linear, repeat_disable;
uniform sampler2DArray ao2 : filter_linear, repeat_disable;
uniform sampler2DArray nor0 : filter_linear, repeat_disable;
uniform sampler2DArray nor1 : filter_linear, repeat_disable;
uniform sampler2DArray nor2 : filter_linear, repeat_disable;
uniform float layer=0.0;
uniform bool mask_mode=false;
uniform bool base_only=false;
vec4 sample_levels(sampler2DArray a,sampler2DArray b,sampler2DArray c,vec3 uv,float lod){ return lod<1.0?mix(textureLod(a,uv,0.0),textureLod(b,uv,0.0),lod):mix(textureLod(b,uv,0.0),textureLod(c,uv,0.0),lod-1.0); }
void fragment(){
    if(mask_mode){ALBEDO=vec3(0.0);EMISSION=vec3(1.0);ROUGHNESS=1.0;METALLIC=0.0;SPECULAR=0.0;}
    else {
        vec2 uv=UV2;
        vec2 extent=vec2(textureSize(col0,0).xy);
        vec2 px=uv*extent;
        float rho=max(length(dFdx(px)),length(dFdy(px)));
        float lod=base_only?0.0:clamp(log2(max(rho,0.000001)),0.0,2.0);
        vec3 coord=vec3(uv,layer);
        ALBEDO=sample_levels(col0,col1,col2,coord,lod).rgb;
        ROUGHNESS=sample_levels(rough0,rough1,rough2,coord,lod).r;
        METALLIC=sample_levels(metal0,metal1,metal2,coord,lod).r;
        AO=sample_levels(ao0,ao1,ao2,coord,lod).r;
        vec3 n=normalize((sample_levels(nor0,nor1,nor2,coord,lod).rgb)*2.0-1.0);
        NORMAL=normalize(TANGENT*n.x+BINORMAL*n.y+NORMAL*n.z);
    }
}
