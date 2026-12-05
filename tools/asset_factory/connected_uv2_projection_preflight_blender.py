"""Native mathutils BVH preflight, never modifies or exports vehicle geometry."""
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.legacy_authored_chain import require
from asset_factory.build import digest

WEIGHTS=((1/3,1/3,1/3),(.6,.2,.2),(.2,.6,.2),(.2,.2,.6))
FRACTIONS=(.005,.02,.05,.1)

def percentiles(values):
    if not values:return None
    a=np.asarray(values,dtype=np.float64)
    return {"min":float(a.min()),"p50":float(np.percentile(a,50)),
            "p95":float(np.percentile(a,95)),"max":float(a.max())}

def audit(high,low):
    hp=[Vector(p) for p in high["positions"]]
    lp=[Vector(p) for p in low["positions"]]
    ln=[Vector(n) for n in low["normals"]]
    diagonal=math.sqrt(sum((max(p[k] for p in hp)-min(p[k] for p in hp))**2 for k in range(3)))
    require(math.isfinite(diagonal) and diagonal>0,"invalid source part extent")
    tree=BVHTree.FromPolygons(hp,high["faces"],all_triangles=True,epsilon=0.0)
    limit=diagonal*FRACTIONS[-1]
    eps=diagonal*1e-6
    distances=[];angles=[];nearest=[];miss=both=contact=zero=0
    samples=0;examples=[]
    for fi,face in enumerate(low["faces"]):
        for wi,weights in enumerate(WEIGHTS):
            samples+=1
            p=sum((lp[i]*w for i,w in zip(face,weights)),Vector((0,0,0)))
            n=sum((ln[i]*w for i,w in zip(face,weights)),Vector((0,0,0)))
            if not all(math.isfinite(component) for component in n) or n.length<=1e-10:
                zero+=1
                continue
            n.normalize()
            closest=tree.find_nearest(p)
            if closest[0] is not None:nearest.append(float(closest[3])/diagonal)
            # Treat an already coincident point as a valid zero-distance hit.
            # For other points query both directions, not arbitrary other parts.
            if closest[0] is not None and closest[3]<=eps:
                chosen=closest
                contact+=1
            else:
                hits=[tree.ray_cast(p,d,limit) for d in (n,-n)]
                valid=[h for h in hits if h[0] is not None]
                both+=len(valid)==2
                if not valid:
                    miss+=1
                    if len(examples)<8:examples.append({"face":fi,"sample":wi,"nearest_fraction":float(closest[3])/diagonal if closest[0] is not None else None})
                    continue
                chosen=min(valid,key=lambda h:h[3])
            distances.append(float(chosen[3])/diagonal)
            # This is geometric hit normal vs authored target normal, not
            # projected texture error; backfaces are reported, not discarded.
            angles.append(math.degrees(math.acos(max(-1.,min(1.,n.dot(chosen[1].normalized()))))))
    require(samples==len(low["faces"])*len(WEIGHTS) and zero==0 and len(distances)+miss==samples,"sample accounting")
    return {"source_triangles":len(high["faces"]),"target_triangles":len(low["faces"]),
            "samples":samples,"misses":miss,"two_direction_hits":both,"coincident":contact,
            "source_local_diagonal":diagonal,"hit_distance_fraction":percentiles(distances),
            "nearest_distance_fraction":percentiles(nearest),"geometric_vs_authored_angle_deg":percentiles(angles),
            "opposite_normal_hits":sum(a>90 for a in angles),
            "hits_by_fraction":{str(f):sum(d<=f for d in distances) for f in FRACTIONS},
            "miss_examples":examples}

def main():
    # Exercise the actual mathutils/BVH path before reading large assets.
    points=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)]
    flat={"positions":points,"normals":[(0.,0.,1.)]*3,"faces":[(0,1,2)]}
    check=audit(flat,flat)
    require(check["samples"]==4 and check["misses"]==0 and check["coincident"]==4
            and check["opposite_normal_hits"]==0,"native BVH coincident control")
    shifted={**flat,"positions":[(x,y,z+.01) for x,y,z in points]}
    check=audit(flat,shifted)
    require(check["samples"]==4 and check["misses"]==0 and check["coincident"]==0
            and check["hit_distance_fraction"]["min"]>0,"native BVH ray control")
    print("APEX_PROJECTION_BVH_CONTROL PASS",flush=True)
    high_path,low_path,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    hashes={"source":digest(high_path),"target":digest(low_path)}
    high=load(high_path);low=load(low_path)
    keys=pair(high,low)
    rows=[]
    for key in keys:
        rows.append({"component":key[0],"material":key[1],**audit(high["parts"][key],low["parts"][key])})
    require(hashes=={"source":digest(high_path),"target":digest(low_path)},"projection source mutation")
    result={"status":"MEASURED","source_sha256":hashes["source"],"target_sha256":hashes["target"],
            "parts":len(rows),"source_triangles":sum(r["source_triangles"] for r in rows),
            "target_triangles":sum(r["target_triangles"] for r in rows),
            "samples":sum(r["samples"] for r in rows),"misses":sum(r["misses"] for r in rows),
            "opposite_normal_hits":sum(r["opposite_normal_hits"] for r in rows),
            "hit_counts":{str(f):sum(r["hits_by_fraction"][str(f)] for r in rows) for f in FRACTIONS},
            "components":rows,"scope":"four barycentric samples per target triangle; local piece/material BVH; no texel coverage or bake qualification",
            "projection":"NOT_RUN","promotion":"BLOCKED"}
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_PROJECTION_PREFLIGHT "+json.dumps({k:v for k,v in result.items() if k!="components"},sort_keys=True),flush=True)

if __name__=="__main__":main()
