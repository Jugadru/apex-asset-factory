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
uniform sampler2DArray tail_col : source_color, filter_linear, repeat_disable;
uniform sampler2DArray tail_orm : filter_linear, repeat_disable;
uniform sampler2DArray tail_nor : filter_linear, repeat_disable;
uniform sampler2D tail_lookup : filter_nearest, repeat_disable;
uniform sampler2DArray coverage_col : source_color, filter_linear, repeat_disable;
uniform sampler2D coverage_lookup : filter_nearest, repeat_disable;

varying flat float chart_layer;
uniform bool recovery_enabled=true;
varying vec2 original_uv;
varying flat vec2 original_ids;
void vertex(){ original_uv=CUSTOM0.xy; original_ids=CUSTOM0.zw; chart_layer=CUSTOM1.x; }
uniform bool mask_mode=false;
uniform bool base_only=false;
vec4 sample_levels(sampler2DArray a,sampler2DArray b,sampler2DArray c,vec3 uv,float lod){ return lod<1.0?mix(textureLod(a,uv,0.0),textureLod(b,uv,0.0),lod):mix(textureLod(b,uv,0.0),textureLod(c,uv,0.0),lod-1.0); }
vec4 tail_at(sampler2DArray tex,vec4 m,vec2 uv){
    vec2 px=uv*2048.0/exp2(m.w)+m.xy;
    return textureLod(tex,vec3(px/vec2(textureSize(tex,0).xy),m.z),0.0);
}
vec4 isolated_cached(sampler2DArray a,sampler2DArray b,sampler2DArray c,sampler2DArray tail,vec4 ml,vec4 mh,vec2 uv,vec2 original,vec3 base,vec2 extent,float lod){
    vec3 shifted=vec3(base.xy+(uv-original)*2048.0/extent,base.z);
    if(lod<=2.0)return sample_levels(a,b,c,shifted,lod);
    if(lod<3.0)return mix(textureLod(c,shifted,0.0),tail_at(tail,ml,uv),lod-2.0);
    return mix(tail_at(tail,ml,uv),tail_at(tail,mh,uv),fract(lod));
}
vec3 coverage_at(vec4 m,vec2 uv){
    vec2 p=uv*2048.0/exp2(m.w)+m.xy;
    return textureLod(coverage_col,vec3(p/vec2(textureSize(coverage_col,0).xy),m.z),0.0).rgb;
}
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
        vec2 dx=dFdx(original_uv),dy=dFdy(original_uv);
        vec2 x=dx*2048.0,y=dy*2048.0;
        float aa=dot(x,x),bb=dot(x,y),cc=dot(y,y);
        float disc=sqrt(max(0.0,(aa-cc)*(aa-cc)+4.0*bb*bb));
        float major=sqrt(max(0.0,0.5*(aa+cc+disc)));
        float minor=abs(x.x*y.y-x.y*y.x)/max(major,0.000001);
        vec2 axis=abs(bb)>0.000001?normalize(vec2(bb,major*major-aa)):(aa>=cc?vec2(1.0,0.0):vec2(0.0,1.0));
        vec2 span=(x*axis.x+y*axis.y)/2048.0;
        vec2 across=(-x*axis.y+y*axis.x)/2048.0;
        float wanted=clamp(log2(max(1.0,max(minor/2.0,major/8.0))),0.0,6.0);
        float step_size=exp2(wanted);
        int taps=int(clamp(ceil(major/step_size),1.0,8.0));
        int across_taps=int(clamp(ceil(minor/step_size),1.0,2.0));
        float w=(recovery_enabled && !base_only)?smoothstep(2.0,4.0,major):0.0;
        int chart=int(original_ids.x+0.5);
        vec3 tc=ALBEDO,to=orm,tn=n;
        if(w>0.0){
            vec4 bounds=texelFetch(tail_lookup,ivec2(chart,4),0);
            int lo=max(3,int(floor(wanted)));
            int hi=min(lo+1,6);
            vec4 ml=vec4(0.0),mh=vec4(0.0);
            if(wanted>2.0){
                ml=texelFetch(tail_lookup,ivec2(chart,lo-3),0);
                mh=texelFetch(tail_lookup,ivec2(chart,hi-3),0);
            }
            float cl=clamp(wanted,2.0,6.0);
            int clo=int(floor(cl)),chi=min(clo+1,6);
            vec4 cm0=texelFetch(coverage_lookup,ivec2(chart,clo-2),0);
            vec4 cm1=texelFetch(coverage_lookup,ivec2(chart,chi-2),0);
            tc=vec3(0.0);to=vec3(0.0);tn=vec3(0.0);
            for(int j=0;j<2;j++){
                if(j>=across_taps)break;
                float cross_offset=(float(j)+0.5)/float(across_taps)-0.5;
                for(int i=0;i<8;i++){
                    if(i>=taps)break;
                    float offset=(float(i)+0.5)/float(taps)-0.5;
                    vec2 sample_uv=clamp(original_uv+span*offset+across*cross_offset,bounds.xy,bounds.zw);
                    tc+=mix(coverage_at(cm0,sample_uv),coverage_at(cm1,sample_uv),fract(cl));
                    to+=isolated_cached(orm0,orm1,orm2,tail_orm,ml,mh,sample_uv,original_uv,coord,extent,wanted).rgb;
                    vec2 txy=isolated_cached(nor0,nor1,nor2,tail_nor,ml,mh,sample_uv,original_uv,coord,extent,wanted).rg*2.0-1.0;
                    tn+=normalize(vec3(txy,sqrt(max(0.0,1.0-dot(txy,txy)))));
                }
            }
            float count=float(taps*across_taps);
            tc/=count;to/=count;tn=normalize(tn);
        }
        // Keep the qualified path's mix and final normalization even at zero weight.
        ALBEDO=mix(ALBEDO,tc,w);AO=mix(AO,to.r,w);
        ROUGHNESS=mix(ROUGHNESS,to.g,w);METALLIC=mix(METALLIC,to.b,w);
        n=normalize(mix(n,tn,w));
        NORMAL=normalize(TANGENT*n.x+BINORMAL*n.y+NORMAL*n.z);
    }
}
