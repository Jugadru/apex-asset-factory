"""Experimental connected chart repair and deterministic packing.

Retain the original connected plan as control. Split only problematic charts;
the source model, original UV0 and triangle order are never changed.
Singleton canonical parameterization may change UV2 stretch: not artistic QA.
"""
from collections import defaultdict
import math
from asset_factory.connected_uv2_audit import RES, MIN_ALTITUDE, audit, cross, labels_for, f32, require

PAD=2.01
GAP=4.02
FLOOR=MIN_ALTITUDE+.02


def altitude(tri):
    edge=max(math.dist(tri[i],tri[(i+1)%3]) for i in range(3))
    return abs(cross(*tri))/edge if edge else 0.


def chart_entries(parts,plans):
    labels=labels_for(parts,plans)
    tris=[tuple(tuple(x*RES for x in q) for q in coords[i:i+3])
          for coords in plans for i in range(0,len(coords),3)]
    groups=defaultdict(list)
    for i,label in enumerate(labels):
        groups[label].append(i)
    entries=[]
    split=0
    singleton_reparameterized=0
    reasons=defaultdict(int)
    for _,ids in sorted(groups.items()):
        # Existing independent intersection audit; ignore its unrelated border/gap metrics.
        check=audit([[tuple(v/RES for v in q) for q in tris[i]] for i in ids],[0]*len(ids))
        if check["overlap_pairs"] or check["degenerate"] or min(altitude(tris[i]) for i in ids)<FLOOR:
            split+=1
            singleton_reparameterized+=len(ids)
            reasons["overlap" if check["overlap_pairs"] else "altitude_or_degenerate"]+=1
            for i in ids:
                # Preserve orientation, use a nondegenerate canonical triangle only
                # in the experimental UV2 channel. Distortion is explicitly unqualified.
                sign=1 if cross(*tris[i])>=0 else -1
                tri=((0.,0.),(4.,0.),(0.,4.*sign))
                entries.append(([i],[tri]))
        else:
            entries.append((ids,[tris[i] for i in ids]))
    require(sum(len(ids) for ids,_ in entries)==len(tris),"chart coverage")
    return entries,{"input_charts":len(groups),"split_charts":split,
                    "split_reasons":dict(reasons),"output_charts":len(entries),
                    "singleton_reparameterized":singleton_reparameterized}


def prepare(entries):
    prepared=[]
    for ids,triangles in entries:
        points=[p for tri in triangles for p in tri]
        x=min(p[0] for p in points);y=min(p[1] for p in points)
        width=max(p[0] for p in points)-x;height=max(p[1] for p in points)-y
        m=min(altitude(t) for t in triangles)
        require(m>0 and width>0 and height>0,"zero chart extent")
        normalized=[tuple((p[0]-x,p[1]-y) for p in t) for t in triangles]
        prepared.append((ids,normalized,width,height,FLOOR/m))
    return prepared


def pack(prepared,scale):
    items=[]
    for ids,tris,w,h,floor in prepared:
        s=max(scale,floor)
        items.append((ids,tris,w*s,h*s,s))
    # First-fit decreasing-height shelves. Rectangle spacing is conservative.
    items.sort(key=lambda q:(-q[3],-q[2],q[0][0]))
    shelves=[]
    placements=[]
    top=PAD
    for ids,tris,w,h,s in items:
        if w>RES-2*PAD or h>RES-2*PAD:
            return None
        slot=next((r for r in shelves if r[2]>=h and r[0]+w<=RES-PAD),None)
        if slot is None:
            if top+h>RES-PAD:
                return None
            slot=[PAD,top,h]
            shelves.append(slot)
            top+=h+GAP
        x,y=slot[:2]
        slot[0]+=w+GAP
        placements.append((ids,tris,x,y,s))
    return placements


def pack_entries(parts,entries,receipt):
    prepared=prepare(entries)
    selected=pack(prepared,0.)
    require(selected is not None,"minimum altitude chart packing infeasible")
    lo,hi=0.,2.
    for _ in range(20):
        mid=(lo+hi)/2
        trial=pack(prepared,mid)
        if trial is None:
            hi=mid
        else:
            lo=mid;selected=trial
    mapped={}
    for ids,triangles,x,y,s in selected:
        for i,tri in zip(ids,triangles):
            require(i not in mapped,"duplicate triangle")
            mapped[i]=[tuple(f32(v/RES) for v in (x+p[0]*s,y+p[1]*s)) for p in tri]
    result=[];offset=0
    for part in parts:
        count=len(part["indices"])//3
        result.append([q for i in range(offset,offset+count) for q in mapped[i]])
        offset+=count
    require(offset==len(mapped),"repack coverage")
    receipt["packing_scale"]=lo
    receipt["stretch"]="NOT_RUN"
    return result,receipt


def repair_plan(parts,plans):
    entries,receipt=chart_entries(parts,plans)
    return pack_entries(parts,entries,receipt)
