"""REV5 candidate: bounded anisotropic sampling of existing isolated mip pages.
The qualified renderer and previous tail compiler are not modified.
"""
import json,hashlib
from pathlib import Path
import numpy as np
from isolated_tail import run_pair as compile_tail
def add_bounds(z,prefix,lod,dest):
    p=f"current-normal-transfer/transfer-0-{lod}/"
    rows=json.loads(z.read(prefix+p+"lit/self-a/frame-audit.json"))
    mapping=json.loads(z.read(prefix+f"agl033r3/lod{lod}/a/ids.json"))
    manifest=dest/"manifest.json";m=json.loads(manifest.read_text())
    width=m["metadata_width"]
    raw=dest/"lookup.raw"
    old=raw.read_bytes()
    if hashlib.sha256(old).hexdigest()!=m["files"]["lookup.raw"]:raise ValueError("lookup provenance")
    if len(old)!=4*width*16:raise ValueError("lookup shape")
    bounds=np.zeros((width,4),np.float32);seen=set()
    for q in mapping:
        chart=int(q["chart"])
        if chart<1 or chart>=width or chart in seen:raise ValueError("chart ID")
        seen.add(chart);r=rows[int(q["surface"])]
        uv=np.asarray(r["uv"],dtype=np.float32).reshape(-1,2)
        ix=np.asarray(r["ids"],dtype=np.int64).reshape(-1,3)[np.asarray(q["faces"],dtype=np.int64)]
        v=uv[ix].reshape(-1,2)
        if not len(v) or not np.isfinite(v).all():raise ValueError("UV bounds")
        bounds[chart]=np.r_[v.min(0),v.max(0)]
    if seen!=set(range(1,width)):raise ValueError("missing chart bounds")
    new=old+bounds.tobytes();raw.write_bytes(new)
    m["files"]["lookup.raw"]=hashlib.sha256(new).hexdigest()
    m["bytes"]+=len(new)-len(old);m["metadata_height"]=5
    manifest.write_text(json.dumps(m,indent=2))
    return m
def run_pair(z,prefix,lod,dest):
    compile_tail(z,prefix,lod,dest)
    return add_bounds(z,prefix,lod,dest)

def prepare_native(source,dest):
    """Generate candidate files from the immutable REV4 source, no in-place edits."""
    source,dest=Path(source),Path(dest)
    def read(n):return (source/n).read_text()
    def write(n,s):(dest/n).write_text(s)
    def replace_once(s,a,b):
        if s.count(a)!=1:raise ValueError("unexpected source: "+a[:60])
        return s.replace(a,b,1)
    bank=replace_once(read("tail_bank.gd"),"int(m.metadata_width),4,false","int(m.metadata_width),int(m.metadata_height),false")
    write("directional_bank.gd",bank)
    s=read("isolated_tail.gdshader")
    a=s.index("void fragment()")
    s=s[:a]+DIRECTIONAL+s[a:]
    a=s.index("        float footprint=");b=s.index("        NORMAL=",a)
    s=s[:a]+FRAGMENT+s[b:]
    write("directional_tail.gdshader",s)
    scene=read("tail_scene.gd")
    for a,b in (("res://tail_bank.gd","res://directional_bank.gd"),("res://isolated_tail.gdshader","res://directional_tail.gdshader"),("res://tail_diagnostic.gdshader","res://directional_diagnostic.gdshader"),("AGL033R4_GRID","AGL033R5_GRID"),("AGL033R4_FULL_SCENE","AGL033R5_FULL_SCENE")):
        scene=scene.replace(a,b) if a=="AGL033R4_GRID" and scene.count(a)==2 else replace_once(scene,a,b)
    write("directional_scene.gd",scene)
    # The weight map must describe this candidate's real transition.
    diag=read("tail_diagnostic.gdshader")
    diag=replace_once(diag,"clamp(log2(max(footprint,0.000001))-2.0,0.0,1.0)","smoothstep(2.0,4.0,major)")
    diag=replace_once(diag,"float footprint=2048.0*sqrt(dot(dx,dx)+dot(dy,dy));","vec2 x=dx*2048.0,y=dy*2048.0;\n    float a=dot(x,x),b=dot(x,y),c=dot(y,y);\n    float major=sqrt(max(0.0,0.5*(a+c+sqrt(max(0.0,(a-c)*(a-c)+4.0*b*b)))));")
    write("directional_diagnostic.gdshader",diag)

DIRECTIONAL="""// Principal footprint axes from the UV Jacobian. At most eight samples.
vec4 isolated_sample(sampler2DArray a,sampler2DArray b,sampler2DArray c,sampler2DArray tail,int chart,vec2 uv,vec2 original,vec3 base,vec2 extent,float lod){
    vec3 shifted=vec3(base.xy+(uv-original)*2048.0/extent,base.z);
    if(lod<=2.0)return sample_levels(a,b,c,shifted,lod);
    if(lod<3.0)return mix(textureLod(c,shifted,0.0),sample_tail(tail,chart,3,uv),lod-2.0);
    return tail_levels(tail,chart,lod,uv);
}
"""
FRAGMENT="""        vec2 x=dx*2048.0,y=dy*2048.0;
        float aa=dot(x,x),bb=dot(x,y),cc=dot(y,y);
        float disc=sqrt(max(0.0,(aa-cc)*(aa-cc)+4.0*bb*bb));
        float major=sqrt(max(0.0,0.5*(aa+cc+disc)));
        float minor=sqrt(max(0.0,0.5*(aa+cc-disc)));
        vec2 axis=abs(bb)>0.000001?normalize(vec2(bb,major*major-aa)):(aa>=cc?vec2(1.0,0.0):vec2(0.0,1.0));
        vec2 span=(x*axis.x+y*axis.y)/2048.0;
        float wanted=clamp(log2(max(1.0,max(minor,major/8.0))),0.0,6.0);
        int taps=int(clamp(ceil(major/max(1.0,exp2(wanted))),1.0,8.0));
        float w=(recovery_enabled && !base_only)?smoothstep(2.0,4.0,major):0.0;
        int chart=int(original_ids.x+0.5);
        vec4 bounds=texelFetch(tail_lookup,ivec2(chart,4),0);
        vec3 tc=ALBEDO,to=orm,tn=n;
        if(w>0.0){
            tc=vec3(0.0);to=vec3(0.0);tn=vec3(0.0);
            for(int i=0;i<8;i++){
                if(i>=taps)break;
                float offset=(float(i)+0.5)/float(taps)-0.5;
                vec2 sample_uv=clamp(original_uv+span*offset,bounds.xy,bounds.zw);
                tc+=isolated_sample(col0,col1,col2,tail_col,chart,sample_uv,original_uv,coord,extent,wanted).rgb;
                to+=isolated_sample(orm0,orm1,orm2,tail_orm,chart,sample_uv,original_uv,coord,extent,wanted).rgb;
                vec2 txy=isolated_sample(nor0,nor1,nor2,tail_nor,chart,sample_uv,original_uv,coord,extent,wanted).rg*2.0-1.0;
                tn+=normalize(vec3(txy,sqrt(max(0.0,1.0-dot(txy,txy)))));
            }
            tc/=float(taps);to/=float(taps);tn=normalize(tn);
        }
        // Keep the qualified path's mix and final normalization even at zero weight.
        ALBEDO=mix(ALBEDO,tc,w);AO=mix(AO,to.r,w);
        ROUGHNESS=mix(ROUGHNESS,to.g,w);METALLIC=mix(METALLIC,to.b,w);
        n=normalize(mix(n,tn,w));
"""
