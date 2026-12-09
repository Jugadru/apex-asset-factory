shader_type spatial;
render_mode unshaded,cull_disabled,fog_disabled;
uniform int mode=3;
uniform float car_id=1.0;
uniform bool instanced=false;
varying flat float stable_id;
varying vec2 original_uv;
varying flat vec2 original_ids;
void vertex(){ original_uv=CUSTOM0.xy; original_ids=CUSTOM0.zw; stable_id=instanced?INSTANCE_CUSTOM.x:car_id; }
vec3 rgb_id(float id){
    return (vec3(mod(id,32.0),mod(floor(id/32.0),32.0),floor(id/1024.0))*6.0+48.0)/255.0;
}
void fragment(){
    vec2 dx=dFdx(original_uv),dy=dFdy(original_uv);
    vec2 x=dx*2048.0,y=dy*2048.0;
    float a=dot(x,x),b=dot(x,y),c=dot(y,y);
    float major=sqrt(max(0.0,0.5*(a+c+sqrt(max(0.0,(a-c)*(a-c)+4.0*b*b)))));
    vec3 data=mode==0?rgb_id(original_ids.x):(mode==1?rgb_id(original_ids.y):vec3(smoothstep(2.0,4.0,major)));
    ALBEDO=mode==3?rgb_id(stable_id):data;
}
