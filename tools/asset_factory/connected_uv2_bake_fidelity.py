"""Measure channel transfer error with an independent native Godot sampling probe."""
import math
import shutil
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.pixel_compare import _decode
from asset_factory.secure_run import run

VIEWS=range(2)
CHANNELS=("mask","albedo","roughness","metallic")

def foreground_metrics(a,b,mask):
    require(len(a)==len(b)==len(mask)>0 and len(a)%4==0,"RGBA coverage")
    count=changed=total=squared=0
    hist=[0]*256
    for i in range(0,len(mask),4):
        if min(mask[i:i+3])<250:
            continue
        delta=[abs(a[i+j]-b[i+j]) for j in range(3)]
        maxd=max(delta)
        hist[maxd]+=1
        count+=1
        changed+=maxd>0
        total+=sum(delta)
        squared+=sum(v*v for v in delta)
    require(count>0,"empty foreground mask")
    require(count<len(mask)//4,"mask covers whole image")
    accum=0
    p95=None
    for value,n in enumerate(hist):
        accum+=n
        if accum>=math.ceil(count*.95):
            p95=value
            break
    return {"pixels":count,"changed_pixels":changed,"mae_rgb8":total/(3*count),
            "rmse_rgb8":math.sqrt(squared/(3*count)),
            "p95_max_rgb8":p95,"max_rgb8":max(i for i,n in enumerate(hist) if n)}

def measure(args,editor,bake_dir,candidate_sha):
    require(digest(editor/"asset.glb")==candidate_sha,"fidelity candidate drift")
    script="connected_uv2_bake_fidelity.gd"
    shutil.copyfile(HERE/script,editor/script)
    maps=bake_dir/"a"
    hashes={k:digest(maps/(k+".png")) for k in CHANNELS if k!="mask"}
    runs={}
    surfaces=None
    for route in ("reference","baked"):
        for trial in ("a","b"):
            tag="fidelity-"+route+"-"+trial
            out=editor/tag
            out.mkdir()
            log=strict_log(run(["xvfb-run","-a",args.godot,"--path",str(editor),
                "--rendering-method","gl_compatibility","--audio-driver","Dummy",
                "--script","res://"+script,"--",route,str(maps),str(out)],editor,editor/(tag+".log"),120))
            r=marker(log,"APEX_BAKE_FIDELITY ")
            require(r["route"]==route and r["views"]==2 and r["channels"]==4 and r["surfaces"]>0,"incomplete capture receipt")
            if surfaces is None:surfaces=r["surfaces"]
            require(r["surfaces"]==surfaces,"surface drift")
            runs[(route,trial)]={f"v{v}-{c}":_decode(out/f"v{v}-{c}.png",960,540)
                                 for v in VIEWS for c in CHANNELS}
        require(runs[(route,"a")]==runs[(route,"b")],"channel capture A/A mismatch "+route)
    ref=runs[("reference","a")];baked=runs[("baked","a")]
    result={}
    for v in VIEWS:
        mask=ref[f"v{v}-mask"]
        require(mask==baked[f"v{v}-mask"],"foreground mask drift")
        for c in CHANNELS[1:]:
            key=f"v{v}-{c}"
            result[key]=foreground_metrics(ref[key][0],baked[key][0],mask[0])|{
                "reference_png_sha256":ref[key][1],"baked_png_sha256":baked[key][1]}
    require(digest(editor/"asset.glb")==candidate_sha and hashes=={
        k:digest(maps/(k+".png")) for k in hashes},"fidelity input changed")
    return {"status":"MEASURED","aa":"PASS","views":2,"surfaces":surfaces,
            "metrics":result,"material_equivalence":"NOT_QUALIFIED",
            "scope":"unshaded RGB8, base mip, two opaque diagnostic views"}
