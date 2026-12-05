"""Diagnose original ray misses; independently compare bounded alternatives."""
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.connected_uv2_projection_preflight_blender import audit,WEIGHTS
from asset_factory.connected_uv2_projection_policy import (RANGES,CONE_DEGREES,MIN_AUTHORED_DOT,
    barycentric,unit,dot,select,classify)
from asset_factory.legacy_authored_chain import require
from asset_factory.build import digest

METHODS=("face","cone15","cone30","cone45","nearest")
def blend(values,face,weights):
    return sum((values[i]*w for i,w in zip(face,weights)),Vector((0,0,0)))

def candidate(hit,high,normal,diagonal,direction):
    if hit[0] is None:return None
    point,geometric,face_id,distance=hit
    face=high["faces"][face_id]
    weights=barycentric(tuple(point),*(tuple(high["positions"][i]) for i in face))
    source_normal=unit(tuple(blend(high["normals"],face,weights)))
    return {"face":face_id,"barycentric":weights,"point_fraction":tuple(float(x)/diagonal for x in point),
            "distance_fraction":float(distance)/diagonal,"source_normal":source_normal,
            "authored_dot":max(-1.,min(1.,dot(tuple(normal),source_normal))),
            "geometric_dot":max(-1.,min(1.,float(normal.dot(geometric.normalized())))),
            "direction":direction}

def ray_candidates(tree,p,n,high,normal,diagonal,label):
    return [c for sign in (1,-1) if (c:=candidate(tree.ray_cast(p,n*sign,diagonal*RANGES[-1]),high,
               normal,diagonal,label+":"+str(sign))) is not None]

def alternative(tree,p,n,face_n,high,diagonal,nearest):
    result={"face":ray_candidates(tree,p,face_n,high,n,diagonal,"face")}
    axis=min((Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))),key=lambda a:abs(a.dot(n)))
    t=n.cross(axis).normalized()
    b=n.cross(t).normalized()
    for degree in CONE_DEGREES:
        theta=math.radians(degree)
        label="cone"+str(degree)
        hits=[]
        for k in range(8):
            phi=k*math.pi/4
            direction=(n*math.cos(theta)+(t*math.cos(phi)+b*math.sin(phi))*math.sin(theta)).normalized()
            hits.extend(ray_candidates(tree,p,direction,high,n,diagonal,label+":"+str(k)))
        result[label]=hits
    c=candidate(nearest,high,n,diagonal,"nearest")
    result["nearest"]=[c] if c is not None else []
    return result

def inspect_part(key,source,target,other_parts):
    reference=audit(source,target)
    high={**source,"positions":[Vector(p) for p in source["positions"]],
          "normals":[Vector(n) for n in source["normals"]]}
    lp=[Vector(p) for p in target["positions"]];ln=[Vector(n) for n in target["normals"]]
    tree=BVHTree.FromPolygons(high["positions"],high["faces"],all_triangles=True,epsilon=0.0)
    diagonal=reference["source_local_diagonal"];eps=diagonal*1e-6
    other_trees=[(material,BVHTree.FromPolygons([Vector(p) for p in part["positions"]],part["faces"],
                    all_triangles=True,epsilon=0.0)) for material,part in other_parts]
    records=[];misses=opposites=0
    for fi,face in enumerate(target["faces"]):
        face_n=(lp[face[1]]-lp[face[0]]).cross(lp[face[2]]-lp[face[0]])
        require(face_n.length>0,"degenerate target triangle")
        face_n.normalize()
        for wi,weights in enumerate(WEIGHTS):
            p=blend(lp,face,weights)
            n=blend(ln,face,weights).normalized()
            nearest=tree.find_nearest(p)
            if nearest[0] is not None and nearest[3]<=eps:
                chosen=nearest
            else:
                hits=[tree.ray_cast(p,d,diagonal*RANGES[-1]) for d in (n,-n)]
                valid=[h for h in hits if h[0] is not None]
                chosen=min(valid,key=lambda h:h[3]) if valid else None
            miss=chosen is None
            opposite=not miss and math.degrees(math.acos(max(-1.,min(1.,n.dot(chosen[1].normalized())))))>90
            misses+=miss;opposites+=opposite
            if not (miss or opposite):continue
            nearest_fraction=float(nearest[3])/diagonal if nearest[0] is not None else None
            base=candidate(chosen,high,n,diagonal,"original") if chosen is not None else None
            methods=alternative(tree,p,n,face_n,high,diagonal,nearest)
            alternatives={name:{str(limit):select(hits,limit) for limit in RANGES} for name,hits in methods.items()}
            # Cross-material proximity is evidence only; never a selectable candidate.
            other=[]
            for material,other_tree in other_trees:
                hit=other_tree.find_nearest(p)
                if hit[0] is not None:other.append({"material":material,"distance_fraction":float(hit[3])/diagonal})
            other.sort(key=lambda x:(x["distance_fraction"],x["material"]))
            records.append({"component":key[0],"material":key[1],"target_face":fi,"sample":wi,
                "target_barycentric":weights,"classification":classify(miss,nearest_fraction),
                "target_position":tuple(p),"target_normal":tuple(n),"baseline":base,
                "nearest_fraction":nearest_fraction,"other_material_nearest":other[:1],
                "alternatives":alternatives})
    require(misses==reference["misses"] and opposites==reference["opposite_normal_hits"],"original preflight reproduction mismatch")
    return reference,records

def summary(records):
    groups={}
    for name in METHODS:
        groups[name]={str(limit):{status:sum(r["alternatives"][name][str(limit)]["status"]==status for r in records)
            for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")} for limit in RANGES}
    return groups

def main():
    source,target,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    hashes={"source":digest(source),"target":digest(target)}
    high=load(source);low=load(target)
    keys=pair(high,low);records=[];parts=[]
    for key in keys:
        others=[(k[1],v) for k,v in high["parts"].items() if k[0]==key[0] and k!=key]
        ref,rows=inspect_part(key,high["parts"][key],low["parts"][key],others)
        records.extend(rows)
        parts.append({"component":key[0],"material":key[1],"samples":ref["samples"],
                      "misses":ref["misses"],"opposite":ref["opposite_normal_hits"]})
    misses=sum(r["misses"] for r in parts);opposite=sum(r["opposite"] for r in parts)
    require(len(records)==misses+opposite,"incomplete problem record coverage")
    require(hashes=={"source":digest(source),"target":digest(target)},"original asset mutation")
    result={"status":"MEASURED","source_sha256":hashes["source"],"target_sha256":hashes["target"],
            "samples":sum(r["samples"] for r in parts),"misses":misses,"opposite":opposite,
            "source_triangles":sum(len(v["faces"]) for v in high["parts"].values()),
            "target_triangles":sum(len(v["faces"]) for v in low["parts"].values()),
            "methods":summary(records),"components":parts,"records":records,
            "screening":{"ranges":RANGES,"min_authored_dot":MIN_AUTHORED_DOT,"cone_degrees":CONE_DEGREES},
            "nearest_only_diagnostic":True,"geometry":"UNCHANGED","vehicle_bake":"NOT_RUN","promotion":"BLOCKED"}
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_INTELLIGENT_PROJECTION "+json.dumps({k:v for k,v in result.items() if k not in ("components","records")},sort_keys=True),flush=True)
if __name__=="__main__":main()
