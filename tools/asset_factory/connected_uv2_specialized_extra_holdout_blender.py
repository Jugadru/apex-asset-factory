"""Independent extra-holdout audit for specialized rim and canopy correspondence."""
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.connected_uv2_steering_cross_lod_blender import EXTRA
from asset_factory.connected_uv2_intelligent_projection_blender import (RIMS,blend,ring_frame,radial,cabin_chart,
    cabin_anchored,curved_longitudinal)
from asset_factory.connected_uv2_projection_policy import select,RANGES,MIN_AUTHORED_DOT
from asset_factory.connected_uv2_projection_preflight_blender import audit
from asset_factory import connected_uv2_projection_preflight_blender as preflight
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require

def measure(key,source,target,src_others,dst_others):
    preflight.WEIGHTS=EXTRA
    ref=audit(source,target)
    high={**source,"positions":[Vector(p) for p in source["positions"]],"normals":[Vector(n) for n in source["normals"]]}
    lp=[Vector(p) for p in target["positions"]];ln=[Vector(n) for n in target["normals"]]
    diag=ref["source_local_diagonal"];eps=diag*1e-6
    tree=BVHTree.FromPolygons(high["positions"],high["faces"],all_triangles=True,epsilon=0.0)
    rim=key[0] in RIMS and key[1]=="alloy"
    cabin=key[0]=="Canopy" and key[1] in ("paint","glass") and bool(src_others) and bool(dst_others)
    if rim:sc,tc=ring_frame(high,diag),ring_frame(target,diag)
    elif cabin:sc,tc=cabin_chart(source,src_others),cabin_chart(target,dst_others)
    else:sc=tc=None
    failures=[];counts={str(r):{"CANDIDATE":0,"AMBIGUOUS":0,"NO_CANDIDATE":0} for r in RANGES};misses=opposite=0;maxdist=0.
    for fi,face in enumerate(target["faces"]):
        face_n=(lp[face[1]]-lp[face[0]]).cross(lp[face[2]]-lp[face[0]]).normalized()
        for wi,weights in enumerate(EXTRA):
            p=blend(lp,face,weights);n=blend(ln,face,weights).normalized()
            nearest=tree.find_nearest(p)
            if nearest[0] is not None and nearest[3]<=eps:chosen=nearest
            else:
                valid=[h for d in (n,-n) if (h:=tree.ray_cast(p,d,diag*RANGES[-1]))[0] is not None]
                chosen=min(valid,key=lambda h:h[3]) if valid else None
            miss=chosen is None
            opp=not miss and n.dot(chosen[1].normalized())<0
            if not (miss or opp):continue
            misses+=miss;opposite+=opp
            hits=[]
            if rim:_,hits,info=radial(p,n,fi,sc,tc,high,diag)
            elif cabin:hits,info=cabin_anchored(p,n,fi,weights,face_n,high,sc,tc,diag,tree,curved_longitudinal)
            else:info={"status":"UNSUPPORTED"}
            hits=[h for h in hits if h["geometric_dot"]>=0 and h["authored_dot"]>=MIN_AUTHORED_DOT]
            for r in RANGES:
                outcome=select(hits,r);counts[str(r)][outcome["status"]]+=1
                if r==RANGES[-1]:
                    if outcome["status"]=="CANDIDATE":maxdist=max(maxdist,outcome["candidate"]["distance_fraction"])
                    else:failures.append({"face":fi,"sample":wi,"weights":weights,"status":outcome["status"],"diagnostics":info})
    require(misses==ref["misses"] and opposite==ref["opposite_normal_hits"],"extra holdout baseline mismatch")
    return {"component":key[0],"material":key[1],"samples":ref["samples"],"misses":misses,"opposite":opposite,
            "method":"radial_profile" if rim else "curved_cabin" if cabin else "unsupported",
            "outcomes":counts,"max_candidate_distance_fraction":maxdist,"failures":failures}

def main():
    src,dst,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    hashes=[digest(src),digest(dst)];a,b=load(src),load(dst);keys=pair(a,b)
    rows=[]
    for k in keys:
        others=lambda asset:[(j[1],v) for j,v in asset["parts"].items() if j[0]==k[0] and j!=k]
        rows.append(measure(k,a["parts"][k],b["parts"][k],others(a),others(b)))
    require(hashes==[digest(src),digest(dst)],"extra holdout source drift")
    problems=sum(r["misses"]+r["opposite"] for r in rows);failures=sum(len(r["failures"]) for r in rows)
    result={"status":"PASS" if failures==0 else "FAIL","hashes":hashes,"samples":sum(r["samples"] for r in rows),
            "problems":problems,"recovered":problems-failures,"unresolved":failures,
            "components":[r for r in rows if r["misses"] or r["opposite"]],
            "scope":"six new barycentric samples per triangle; no texel baking","promotion":"BLOCKED"}
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_SPECIALIZED_EXTRA_HOLDOUT "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
