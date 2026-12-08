shader_type spatial;
render_mode unshaded,cull_disabled,fog_disabled;
uniform int mode=0;
varying vec2 original_uv;
varying flat vec2 original_ids;
void vertex(){ original_uv=CUSTOM0.xy; original_ids=CUSTOM0.zw; }
vec3 rgb_id(float id){
    return (vec3(mod(id,32.0),mod(floor(id/32.0),32.0),floor(id/1024.0))*6.0+48.0)/255.0;
}
void fragment(){
    vec2 dx=dFdx(original_uv),dy=dFdy(original_uv);
    float footprint=2048.0*sqrt(dot(dx,dx)+dot(dy,dy));
    vec3 data=mode==0?rgb_id(original_ids.x):(mode==1?rgb_id(original_ids.y):vec3(clamp(log2(max(footprint,0.000001))-2.0,0.0,1.0)));
    ALBEDO=data;
}
