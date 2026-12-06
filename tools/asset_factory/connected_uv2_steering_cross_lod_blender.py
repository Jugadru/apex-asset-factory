"""Independent native cross-LOD comparison on exported corrected vehicle copies."""
import json
from pathlib import Path
import sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.connected_uv2_projection_preflight_blender import audit
from asset_factory import connected_uv2_projection_preflight_blender as preflight
from asset_factory.legacy_authored_chain import require
from asset_factory.build import digest

HISTORICAL=preflight.WEIGHTS
HOLDOUT=((.5,.3,.2),(.2,.5,.3),(.3,.2,.5))
# A second independently fixed grid, never used to tune the geometry.
EXTRA=((.7,.15,.15),(.15,.7,.15),(.15,.15,.7),(.4,.4,.2),(.4,.2,.4),(.2,.4,.4))

def canonical(part):
    # Cyclic permutation is allowed, winding reversal is not.
    out=Counter()
    for f in part["faces"]:
        corners=tuple((tuple(part["positions"][i]),tuple(part["normals"][i])) for i in f)
        out[min(corners[i:]+corners[:i] for i in range(3))]+=1
    return out

def metrics(h,l,weights):
    preflight.WEIGHTS=weights
    a=audit(h,l)
    return {"samples":a["samples"],"misses":a["misses"],"opposite":a["opposite_normal_hits"],
            "hits_by_fraction":a["hits_by_fraction"]}

def main():
    old0,old1,new0,new1,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    inputs=(old0,old1,new0,new1);hashes=[digest(p) for p in inputs]
    a,b,c,d=map(load,inputs)
    keys=pair(a,b);require(keys==pair(c,d)==pair(a,c)==pair(b,d),"corrected pair identity")
    steering=("Steering_Rim","carbon")
    require(steering in keys,"missing corrected steering")
    groups={}
    for name,weights in (("historical",HISTORICAL),("holdout",HOLDOUT),("extra_holdout",EXTRA)):
        original={"samples":0,"misses":0,"opposite":0}
        corrected=dict(original)
        differences=[]
        for key in keys:
            old=metrics(a["parts"][key],b["parts"][key],weights)
            new=metrics(c["parts"][key],d["parts"][key],weights)
            for k in original:original[k]+=old[k];corrected[k]+=new[k]
            if key==steering:
                require(old["samples"]==new["samples"] and new["misses"]==new["opposite"]==0,
                        "corrected steering cross-LOD failure")
                steering_row={"original":old,"corrected":new}
            else:
                require(canonical(a["parts"][key])==canonical(c["parts"][key]) and
                        canonical(b["parts"][key])==canonical(d["parts"][key]),
                        "non-steering oriented corner geometry drift: "+str(key))
                if old!=new:differences.append({"component":key[0],"material":key[1],"original":old,"corrected":new})
                require(new["misses"]<=old["misses"] and new["opposite"]<=old["opposite"],
                        "non-steering cross-LOD projection regression: "+str(key))
        groups[name]={"original":original,"corrected":corrected,"steering":steering_row,
                      "nonsteering_measurement_differences":differences}
    require(hashes==[digest(p) for p in inputs],"cross-LOD input mutated")
    result={"status":"PASS","hashes":hashes,"groups":groups,"nonsteering_oriented_geometry":"EXACT",
            "scope":"sampled local BVH, not texel baking; baseline misses retained for specialized projection",
            "promotion":"BLOCKED"}
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_CORRECTED_CROSS_LOD "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
