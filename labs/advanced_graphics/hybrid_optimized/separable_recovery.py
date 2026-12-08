"""Generate the unchanged REV8 separable candidate from pinned directional sources."""
import hashlib
from pathlib import Path
from directional_tail import prepare_native as directional_native

def exact(s,a,b):
    if s.count(a)!=1:raise ValueError("source drift: "+a[:60])
    return s.replace(a,b,1)

def blob(s):
    b=s.encode()
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()

def prepare_native(source,dest):
    source,dest=Path(source),Path(dest)
    directional_native(source,dest)
    s=(dest/"directional_tail.gdshader").read_text()
    s=exact(s,"uniform sampler2D tail_lookup : filter_nearest, repeat_disable;","uniform sampler2D tail_lookup : filter_nearest, repeat_disable;\nuniform sampler2DArray coverage_col : source_color, filter_linear, repeat_disable;\nuniform sampler2D coverage_lookup : filter_nearest, repeat_disable;\n")
    i=s.index("void fragment()")
    s=s[:i]+COVERAGE+s[i:]
    s=exact(s,"float minor=sqrt(max(0.0,0.5*(aa+cc-disc)));","float minor=abs(x.x*y.y-x.y*y.x)/max(major,0.000001);")
    a=s.index("        vec2 span=");b=s.index("        // Keep the qualified path",a)
    s=s[:a]+QUADRATURE+s[b:]
    if blob(s)!="131fb3b5ca3421af341bc5aa67af1b5b5be41268":raise ValueError("REV8 shader identity")
    (dest/"separable.gdshader").write_text(s)
    s=(dest/"directional_scene.gd").read_text()
    s=exact(s,"res://directional_tail.gdshader","res://separable.gdshader")
    s=exact(s,"if args.size()!=4","if args.size()!=5")
    s=exact(s,"    var diagnostic:=",LOAD+"    var diagnostic:=")
    s=exact(s,"            for k in bank:mat.set_shader_parameter(k,bank[k])","            for k in bank:mat.set_shader_parameter(k,bank[k])\n            for k in controls:mat.set_shader_parameter(k,controls[k])")
    s=s.replace("AGL033R5_GRID","AGL033R8_GRID").replace("AGL033R5_FULL_SCENE","AGL033R8_FULL_SCENE")
    if blob(s)!="2f2d73db5ac33e8eaa09e2f418543d2f9b8e5907":raise ValueError("REV8 scene identity")
    (dest/"separable_scene.gd").write_text(s)

COVERAGE="""vec3 coverage_sample(int chart,int level,vec2 uv){
    vec4 m=texelFetch(coverage_lookup,ivec2(chart,level-2),0);
    vec2 p=uv*2048.0/exp2(m.w)+m.xy;
    return textureLod(coverage_col,vec3(p/vec2(textureSize(coverage_col,0).xy),m.z),0.0).rgb;
}
vec3 coverage_levels(int chart,float lod,vec2 uv){
    float l=clamp(lod,2.0,6.0);
    int lo=int(floor(l)),hi=min(lo+1,6);
    return mix(coverage_sample(chart,lo,uv),coverage_sample(chart,hi,uv),fract(l));
}
"""
QUADRATURE="""        vec2 span=(x*axis.x+y*axis.y)/2048.0;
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
            tc=vec3(0.0);to=vec3(0.0);tn=vec3(0.0);
            for(int j=0;j<2;j++){
                if(j>=across_taps)break;
                float cross_offset=(float(j)+0.5)/float(across_taps)-0.5;
                for(int i=0;i<8;i++){
                    if(i>=taps)break;
                    float offset=(float(i)+0.5)/float(taps)-0.5;
                    vec2 sample_uv=clamp(original_uv+span*offset+across*cross_offset,bounds.xy,bounds.zw);
                    tc+=coverage_levels(chart,wanted,sample_uv);
                    to+=isolated_sample(orm0,orm1,orm2,tail_orm,chart,sample_uv,original_uv,coord,extent,wanted).rgb;
                    vec2 txy=isolated_sample(nor0,nor1,nor2,tail_nor,chart,sample_uv,original_uv,coord,extent,wanted).rg*2.0-1.0;
                    tn+=normalize(vec3(txy,sqrt(max(0.0,1.0-dot(txy,txy)))));
                }
            }
            float count=float(taps*across_taps);
            tc/=count;to/=count;tn=normalize(tn);
        }
"""
LOAD="""    var controls:Dictionary={}
    var cm:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(args[4].path_join("manifest.json")))
    var images:Array[Image]=[]
    for layer in range(int(cm.pages)):
        var raw:=FileAccess.get_file_as_bytes(args[4].path_join("coverage-%d.raw"%layer))
        var im:=Image.create_from_data(int(cm.page_size),int(cm.page_size),false,Image.FORMAT_RGBA8,raw)
        if im==null or im.get_data()!=raw:quit(20);return
        images.append(im)
    var tex:=Texture2DArray.new()
    if tex.create_from_images(images)!=OK:quit(21);return
    for i in range(images.size()):
        if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(22);return
    controls["coverage_col"]=tex
    var raw:=FileAccess.get_file_as_bytes(args[4].path_join("coverage_lookup.raw"))
    var lookup:=Image.create_from_data(int(cm.metadata_width),int(cm.metadata_height),false,Image.FORMAT_RGBAF,raw)
    var lookup_tex:=ImageTexture.create_from_image(lookup)
    if lookup_tex.get_image().get_data()!=raw:quit(23);return
    controls["coverage_lookup"]=lookup_tex
"""
