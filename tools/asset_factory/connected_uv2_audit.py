"""Global UV2 metrics and native correspondence for connected charts.

No grid cell assumptions. All coordinates in pixel space during geometry QA.
Adjacent triangles may share edges; positive area intersections fail.
"""
from collections import defaultdict
from itertools import permutations
import math
import struct

RES=2048
TOL=3e-5
MIN_ALTITUDE=1.25
MIN_GAP=4.0
MIN_BORDER=2.0
EPS=1e-6

def require(ok,message):
    if not ok: raise ValueError(message)

def f32(x): return struct.unpack("<f",struct.pack("<f",x))[0]

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def positive_intersection(a,b):
    for tri,other in ((a,b),(b,a)):
        for i,p in enumerate(tri):
            q=tri[(i+1)%3]
            length=math.dist(p,q)
            if length==0:return False
            direction=1 if cross(p,q,tri[(i+2)%3])>0 else -1
            if max(direction*cross(p,q,v)/length for v in other)<=EPS:
                return False
    return True

def point_segment(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    denom=dx*dx+dy*dy
    if not denom:return math.dist(p,a)
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/denom))
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)

def gap(a,b):
    return min(point_segment(p,q,t[(i+1)%3])
               for s,t in ((a,b),(b,a)) for p in s for i,q in enumerate(t))

def labels_for(parts,plans):
    """Connect across exactly coincident position+UV2 edges within a primitive."""
    require(len(parts)==len(plans),"chart plan coverage")
    labels=[];offset=0
    for part,uv in zip(parts,plans):
        pos,ids=part["positions"],part["indices"]
        require(len(uv)==len(ids) and len(ids)%3==0,"corner plan coverage")
        count=len(ids)//3
        parent=list(range(count))
        def find(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]];i=parent[i]
            return i
        edges={}
        for j in range(count):
            corners=[(tuple(pos[ids[3*j+k]]),tuple(uv[3*j+k])) for k in range(3)]
            for a,b in zip(corners,corners[1:]+corners[:1]):
                key=tuple(sorted((a,b)))
                if key in edges:
                    parent[find(j)]=find(edges[key])
                else:edges[key]=j
        roots=[find(i) for i in range(count)]
        labels.extend(offset+i for i in roots)
        offset+=count
    return labels

def audit(triangles,labels, *, overlapping_faces=None):
    require(len(triangles)==len(labels)>0,"missing atlas triangles")
    areas=[];altitudes=[];border=math.inf;valid=[]
    zero=0;out=0
    for tri in triangles:
        require(len(tri)==3 and all(len(p)==2 and all(math.isfinite(x) for x in p) for p in tri),"invalid UV2 row")
        uv=[tuple(x*RES for x in p) for p in tri]
        out+=any(not 0<=x<=RES for p in uv for x in p)
        border=min(border,*(min(x,RES-x) for p in uv for x in p))
        area=abs(cross(*uv))/2
        edge=max(math.dist(uv[i],uv[(i+1)%3]) for i in range(3))
        zero+=area<=1e-12*RES**2
        altitudes.append(2*area/edge if edge else 0.)
        areas.append(area)
        valid.append(uv)
    bins=defaultdict(list);hits=0;close=0;checks=0
    # Expanded bins cover every pair closer than four pixels. Report a
    # certified lower bound, not an invented global nearest distance.
    gap_bound=MIN_GAP
    for i,a in enumerate(valid):
        box=[(math.floor((min(p[k] for p in a)-MIN_GAP)/32),
              math.floor((max(p[k] for p in a)+MIN_GAP)/32)) for k in (0,1)]
        buckets=[(x,y) for x in range(box[0][0],box[0][1]+1) for y in range(box[1][0],box[1][1]+1)]
        require(len(buckets)<=5000,"UV2 spatial budget")
        candidates={j for b in buckets for j in bins[b]}
        checks+=len(candidates)
        require(checks<=3000000,"UV2 pair budget")
        for j in candidates:
            b=valid[j]
            overlap=positive_intersection(a,b)
            hits+=overlap
            if overlap and overlapping_faces is not None:
                overlapping_faces.update((i, j))
            if labels[i]!=labels[j]:
                distance=0. if overlap else gap(a,b)
                gap_bound=min(gap_bound,distance)
                close+=distance<MIN_GAP-.001
        for bucket in buckets:bins[bucket].append(i)
    subpixel=sum(x<1 for x in altitudes)
    small=sum(x<MIN_ALTITUDE for x in altitudes)
    occupied=math.fsum(areas)/RES**2
    good=not(zero or out or hits or close or small) and border>=MIN_BORDER-.001 and occupied<=1
    return {"status":"PASS" if good else "FAIL","triangles":len(valid),"charts":len(set(labels)),
            "degenerate":zero,"out_of_bounds":out,"overlap_pairs":hits,"chart_gap_violations":close,
            "min_chart_gap_lower_bound_px":gap_bound,"min_atlas_border_px":border,
            "min_altitude_px":min(altitudes),"subpixel_altitude_triangles":subpixel,
            "below_1_25px":small,"occupied_uv_fraction":occupied,
            "min_area_px2":min(areas),"pair_checks":checks}

def compare_native(expected,actual,labels,flip_v=False):
    require(len(expected)==len(actual)==len(labels)>0,"native UV count")
    def key(tri):
        return tuple(math.floor(sum(p[k] for p in tri)/3*RES) for k in (2,3))
    bins=defaultdict(list)
    for i,tri in enumerate(expected):bins[key(tri)].append(i)
    seen=set();matched=[];native_labels=[];max0=max2=0.
    for tri in actual:
        require(len(tri)==3 and all(len(p)==4 and all(math.isfinite(v) for v in p) for p in tri),"native UV row")
        a=[(p[0],1-p[1] if flip_v else p[1],p[2],1-p[3] if flip_v else p[3]) for p in tri]
        x,y=key(a);matches={}
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for i in bins[x+dx,y+dy]:
                    if i in seen:continue
                    for perm in permutations(expected[i]):
                        e0=max(abs(p[k]-q[k]) for p,q in zip(a,perm) for k in (0,1))
                        e2=max(abs(p[k]-q[k]) for p,q in zip(a,perm) for k in (2,3))
                        if max(e0,e2)<=TOL:
                            old=matches.get(i,(math.inf,math.inf))
                            matches[i]=min(old,(e0,e2),key=lambda e:(max(e),e))
        require(len(matches)==1,"native UV triangle missing or ambiguous")
        i,(e0,e2)=next(iter(matches.items()))
        seen.add(i);matched.append([p[2:] for p in a]);native_labels.append(labels[i])
        max0=max(max0,e0);max2=max(max2,e2)
    require(len(seen)==len(expected),"native coverage")
    return audit(matched,native_labels)|{"uv0_max_abs_delta":max0,"uv2_max_abs_delta":max2,"v_flipped":flip_v}
