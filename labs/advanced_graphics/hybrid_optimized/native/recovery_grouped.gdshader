shader_type spatial;
render_mode cull_disabled, fog_disabled;
uniform sampler2DArray col0 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray col1 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray col2 : source_color, filter_linear, repeat_disable;
uniform sampler2DArray nor0 : filter_linear, repeat_disable;
uniform sampler2DArray nor1 : filter_linear, repeat_disable;
uniform sampler2DArray nor2 : filter_linear, repeat_disable;
uniform sampler2DArray orm0 : filter_linear, repeat_disable;
uniform sampler2DArray orm1 : filter_linear, repeat_disable;
uniform sampler2DArray orm2 : filter_linear, repeat_disable;
uniform sampler2D fallback_col : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D fallback_rough : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D fallback_metal : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D fallback_ao : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D fallback_nor : filter_linear_mipmap_anisotropic, repeat_disable;
varying flat float chart_layer;
uniform bool recovery_enabled=true;
varying vec2 original_uv;
varying flat vec2 original_ids;
void vertex(){ original_uv=CUSTOM0.xy; original_ids=CUSTOM0.zw; chart_layer=CUSTOM1.x; }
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
        vec3 coord=vec3(uv,chart_layer);
        ALBEDO=sample_levels(col0,col1,col2,coord,lod).rgb;
        vec3 orm=sample_levels(orm0,orm1,orm2,coord,lod).rgb;
        AO=orm.r; ROUGHNESS=orm.g; METALLIC=orm.b;
        vec2 xy=sample_levels(nor0,nor1,nor2,coord,lod).rg*2.0-1.0;
        vec3 n=normalize(vec3(xy,sqrt(max(0.0,1.0-dot(xy,xy)))));
        // Coverage is geometric: independent of family, camera view, or comparison result.
        vec2 dx=dFdx(original_uv),dy=dFdy(original_uv);
        float footprint=2048.0*sqrt(dot(dx,dx)+dot(dy,dy));
        float w=(recovery_enabled && !base_only)?smoothstep(2.0,4.0,footprint):0.0;
        ALBEDO=mix(ALBEDO,textureGrad(fallback_col,original_uv,dx,dy).rgb,w);
        AO=mix(AO,textureGrad(fallback_ao,original_uv,dx,dy).r,w);
        ROUGHNESS=mix(ROUGHNESS,textureGrad(fallback_rough,original_uv,dx,dy).r,w);
        METALLIC=mix(METALLIC,textureGrad(fallback_metal,original_uv,dx,dy).r,w);
        vec3 old_n=normalize(textureGrad(fallback_nor,original_uv,dx,dy).rgb*2.0-1.0);
        n=normalize(mix(n,old_n,w));
        NORMAL=normalize(TANGENT*n.x+BINORMAL*n.y+NORMAL*n.z);
    }
}
