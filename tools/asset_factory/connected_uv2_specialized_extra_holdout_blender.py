"""Independent extra-holdout audit for specialized rim and canopy correspondence."""
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import closest_point_on_tri
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.connected_uv2_steering_cross_lod_blender import HISTORICAL,HOLDOUT,EXTRA
from asset_factory.connected_uv2_intelligent_projection_blender import (RIMS,blend,ring_frame,radial,cabin_chart,
    cabin_anchored,curved_longitudinal,candidate,triangle_geometry)
from asset_factory.connected_uv2_projection_policy import select,RANGES,MIN_AUTHORED_DOT
from asset_factory.connected_uv2_projection_preflight_blender import audit
from asset_factory import connected_uv2_projection_preflight_blender as preflight
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require

def adjacent_chart(p,n,fi,weights,face_n,high,source_chart,target_chart,diag):
    # Independent bounded comparator for impossible longitudinal transport.
    # Only a neighboring source strip sharing an actual material-local edge
    # with the original strip is eligible. No cross-material or cap search.
    if source_chart is None or target_chart is None or fi not in target_chart["charts"]:
        return [],{"status":"UNSUPPORTED_CHART"}
    strip,uv=target_chart["charts"][fi]
    z=sum(w*v[1] for w,v in zip(weights,uv))
    source_ids=[sf for sf,_ in source_chart["strips"].get(strip,[])]
    def edges(sf):
        pts=[tuple(high["positions"][i]) for i in high["faces"][sf]]
        return {tuple(sorted((a,b))) for a,b in zip(pts,pts[1:]+pts[:1])}
    edge_set=set().union(*(edges(sf) for sf in source_ids))
    hits=[];tested=0;rejected={"orientation":0,"distance":0,"authored":0}
    for adjacent in ((strip-1)%16,(strip+1)%16):
        # Restrict to the connected material-local portion of each neighbor.
        faces=[sf for sf,_ in source_chart["strips"].get(adjacent,[])]
        es={sf:edges(sf) for sf in faces}
        connected={sf for sf in faces if es[sf]&edge_set}
        while True:
            boundary=set().union(*(es[sf] for sf in connected))
            new={sf for sf in faces if es[sf]&boundary}
            if new<=connected:break
            connected|=new
        for sf in sorted(connected):
            ps=[high["positions"][i] for i in high["faces"][sf]]
            if z<min(v[2] for v in ps)-diag*RANGES[-1] or z>max(v[2] for v in ps)+diag*RANGES[-1]:continue
            tested+=1
            # Strictly interior triangle, with a fixed barycentric inset;
            # distance is measured in actual 3D, not parameter space.
            center=sum(ps,Vector((0,0,0)))/3
            inset=[v.lerp(center,3e-4) for v in ps]
            q=closest_point_on_tri(p,*inset)
            gn,_=triangle_geometry(high,high["faces"][sf])
            if gn.dot(face_n)<0 or gn.dot(n)<0:
                rejected["orientation"]+=1;continue
            distance=(q-p).length
            if distance>diag*RANGES[-1]:
                rejected["distance"]+=1;continue
            c=candidate((q,gn,sf,distance),high,n,diag,"adjacent_chart_interior")
            if c["authored_dot"]<MIN_AUTHORED_DOT:
                rejected["authored"]+=1;continue
            if min(c["barycentric"])<=0:continue
            hits.append(c|{"source_strip":adjacent,"target_strip":strip,"shared_material_edge":True})
    return hits,{"status":"CONSTRUCTED" if hits else "NO_INTERIOR_ORIENTED_HIT","target_strip":strip,
                 "tested":tested,"rejected":rejected}

def adjacent_controls():
    # Two planar triangles with a genuine shared edge. The target strip
    # and neighbor are distinct; a nearby disconnected patch is forbidden.
    ps=[Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0),(1,1,0),
                            (1.01,0,0),(2,0,0),(1.01,1,0))]
    n=Vector((0,0,1))
    h={"positions":ps,"normals":[n.copy() for _ in ps],"faces":[(0,1,2),(1,3,2),(4,5,6)]}
    src={"strips":{0:[(0,((0.,0.),(1.,0.),(0.,1.)))],
                   1:[(1,((0.,0.),(1.,0.),(0.,1.))),(2,((0.,0.),(1.,0.),(0.,1.)))]}}
    dst={"charts":{0:(0,((0.,0.),(1.,0.),(0.,0.)))}}
    p=Vector((.7,.7,.01));weights=(.2,.4,.4)
    hits,info=adjacent_chart(p,n,0,weights,n,h,src,dst,1.)
    require(len(hits)==1 and hits[0]["face"]==1 and select(hits,.02)["status"]=="CANDIDATE",
            "connected adjacent interior positive control")
    require(select(hits,.005)["status"]=="NO_CANDIDATE","adjacent distance control")
    disconnected={"strips":{0:src["strips"][0],1:[src["strips"][1][1]]}}
    require(not adjacent_chart(p,n,0,weights,n,h,disconnected,dst,1.)[0],
            "adjacent disconnected material patch rejected")
    inverted={**h,"faces":[(0,1,2),(1,2,3),(4,5,6)]}
    require(not adjacent_chart(p,n,0,weights,n,inverted,src,dst,1.)[0],
            "adjacent inverted winding rejected")
    require(not adjacent_chart(p,-n,0,weights,n,h,src,dst,1.)[0],
            "adjacent opposite authored normal rejected")
    print("APEX_ADJACENT_CHART_CONTROLS PASS",flush=True)

def measure(key,source,target,src_others,dst_others,grid=EXTRA):
    preflight.WEIGHTS=grid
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
    fallbacks=[];failures=[];counts={str(r):{"CANDIDATE":0,"AMBIGUOUS":0,"NO_CANDIDATE":0} for r in RANGES};misses=opposite=0;maxdist=0.
    base_counts={str(r):{"CANDIDATE":0,"AMBIGUOUS":0,"NO_CANDIDATE":0} for r in RANGES}
    for fi,face in enumerate(target["faces"]):
        face_n=(lp[face[1]]-lp[face[0]]).cross(lp[face[2]]-lp[face[0]]).normalized()
        for wi,weights in enumerate(grid):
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
            base={str(r):select(hits,r) for r in RANGES}
            for r in RANGES:base_counts[str(r)][base[str(r)]["status"]]+=1
            alternative=[];detail=None
            if cabin and base[str(RANGES[-1])]["status"]=="NO_CANDIDATE":
                alternative,detail=adjacent_chart(p,n,fi,weights,face_n,high,sc,tc,diag)
                fallbacks.append({"face":fi,"sample":wi,"weights":weights,"curved_diagnostics":info,
                    "adjacent_diagnostics":detail,"outcomes":{str(r):select(alternative,r) for r in RANGES}})
            for r in RANGES:
                outcome=base[str(r)]
                if alternative and outcome["status"]=="NO_CANDIDATE":outcome=select(alternative,r)
                counts[str(r)][outcome["status"]]+=1
                if r==RANGES[-1]:
                    if outcome["status"]=="CANDIDATE":maxdist=max(maxdist,outcome["candidate"]["distance_fraction"])
                    else:failures.append({"face":fi,"sample":wi,"weights":weights,"status":outcome["status"],"diagnostics":info})
    require(misses==ref["misses"] and opposite==ref["opposite_normal_hits"],"extra holdout baseline mismatch")
    return {"component":key[0],"material":key[1],"samples":ref["samples"],"misses":misses,"opposite":opposite,
            "method":"radial_profile" if rim else "curved_cabin" if cabin else "unsupported",
            "outcomes":counts,"curved_or_radial_baseline":base_counts,"adjacent_trials":fallbacks,"max_candidate_distance_fraction":maxdist,"failures":failures}

def main():
    adjacent_controls()
    argv=sys.argv[sys.argv.index("--")+1:]
    src,dst,out=map(Path,argv[:3])
    mode=argv[3] if len(argv)==4 else "extra"
    grid={"historical":HISTORICAL,"holdout":HOLDOUT,"extra":EXTRA}[mode]
    require(len(argv) in (3,4),"projection grid arguments")
    hashes=[digest(src),digest(dst)];a,b=load(src),load(dst);keys=pair(a,b)
    rows=[]
    for k in keys:
        others=lambda asset:[(j[1],v) for j,v in asset["parts"].items() if j[0]==k[0] and j!=k]
        rows.append(measure(k,a["parts"][k],b["parts"][k],others(a),others(b),grid))
    require(hashes==[digest(src),digest(dst)],"extra holdout source drift")
    problems=sum(r["misses"]+r["opposite"] for r in rows);failures=sum(len(r["failures"]) for r in rows)
    result={"status":"PASS" if failures==0 else "FAIL","hashes":hashes,"samples":sum(r["samples"] for r in rows),
            "problems":problems,"recovered":problems-failures,"unresolved":failures,
            "components":[r for r in rows if r["misses"] or r["opposite"]],
            "scope":"six new barycentric samples per triangle; no texel baking","promotion":"BLOCKED"}
    if mode!="extra":result["scope"]=mode+" barycentric grid; no texel baking"
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_SPECIALIZED_EXTRA_HOLDOUT "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
