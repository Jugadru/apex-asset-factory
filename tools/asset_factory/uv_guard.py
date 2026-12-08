"""Experimental index-only UV-aware interior edge collapse.

Conservative surface-local prototype. No production use, no global UV overlap
or silhouette guarantee. Returns BLOCKED instead of discarding triangles.
"""
from collections import Counter, defaultdict
from math import isfinite, sqrt

EPS = 1e-12

def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def normal(p,t): return cross(sub(p[t[1]],p[t[0]]),sub(p[t[2]],p[t[0]]))
def uv_area(uv,t):
    a,b=sub(uv[t[1]],uv[t[0]]),sub(uv[t[2]],uv[t[0]])
    return a[0]*b[1]-a[1]*b[0]
def edges(t): return [tuple(sorted((t[i],t[(i+1)%3]))) for i in range(3)]
def topology(faces):
    counts=Counter(e for t in faces for e in edges(t)); verts=set(v for t in faces for v in t)
    return counts, {e for e,n in counts.items() if n==1}, len(verts)-len(counts)+len(faces)
def validate(p,uv,faces):
    if len(p)!=len(uv) or not faces or any(len(x)!=3 or not all(map(isfinite,x)) for x in p) or any(len(x)!=2 or not all(map(isfinite,x)) for x in uv): raise ValueError("invalid vertex arrays")
    seen=set()
    for t in faces:
        if len(t)!=3 or len(set(t))!=3 or any(type(i)!=int or i<0 or i>=len(p) for i in t): raise ValueError("invalid triangle")
        key=tuple(sorted(t))
        if key in seen: raise ValueError("duplicate triangle")
        seen.add(key)
        n=normal(p,t)
        if abs(uv_area(uv,t))<=EPS or dot(n,n)<=EPS**2: raise ValueError("degenerate input triangle")
    counts,_,_=topology(faces)
    if any(n>2 for n in counts.values()): raise ValueError("nonmanifold edge")
    oriented=Counter((t[i],t[(i+1)%3]) for t in faces for i in range(3))
    if any(n>1 for n in oriented.values()): raise ValueError("inconsistent winding")

def simplify(p,uv,faces,target,*,uv2=None,normal_cos=0.8,max_collapses=256,max_attempts=4096,allow_locked_destination=False):
    faces=[tuple(t) for t in faces]; validate(p,uv,faces)
    if uv2 is not None: validate(p,uv2,faces)
    if type(target)!=int or target<1 or target>len(faces): raise ValueError("invalid target")
    if not 0<=normal_cos<=1 or type(max_collapses)!=int or max_collapses<1 or type(max_attempts)!=int or max_attempts<1: raise ValueError("invalid limit")
    if type(allow_locked_destination)!=bool: raise ValueError("invalid destination policy")
    original=tuple(faces); _, boundary, chi=topology(faces)
    locked={v for e in boundary for v in e}
    groups=defaultdict(list)
    for i,pos in enumerate(p): groups[tuple(pos)].append(i)
    for ids in groups.values():
        if len(ids)>1: locked.update(ids)
    original_locked=locked & {v for t in faces for v in t}
    accepted=0; attempts=0; locked_destinations=0; rejected=Counter(); reason="constraints"
    if (len(faces)-target)%2:
        return {"status":"BLOCKED","reason":"interior collapse parity","triangles":len(faces),"target":target,"accepted_collapses":0,"attempts":0}
    while len(faces)>target:
        if accepted>=max_collapses or attempts>=max_attempts:
            reason="work budget"; break
        edge_counts,_,_=topology(faces); adj=defaultdict(set); stars=defaultdict(list)
        for idx,t in enumerate(faces):
            for v in t: stars[v].append(idx)
            for a,b in edges(t): adj[a].add(b);adj[b].add(a)
        candidates=[]
        for a,b in edge_counts:
            if a in locked and b in locked: continue
            if not allow_locked_destination and (a in locked or b in locked): continue
            d=dot(sub(p[a],p[b]),sub(p[a],p[b])); q=dot(sub(uv[a],uv[b]),sub(uv[a],uv[b]))
            if uv2 is not None: q+=dot(sub(uv2[a],uv2[b]),sub(uv2[a],uv2[b]))
            # Directed collapse: protected rows may be destinations, never removed.
            if a not in locked: candidates.append((d+q,a,b))
            if b not in locked: candidates.append((d+q,b,a))
        changed=False
        for _,remove,keep in sorted(candidates):
            if attempts>=max_attempts:
                reason="work budget"; break
            attempts+=1
            common=set(stars[remove])&set(stars[keep]); opposite={v for j in common for v in faces[j]}-{remove,keep}
            if len(common)!=2 or adj[remove]&adj[keep]!=opposite or len(faces)-len(common)<target:
                rejected["link_or_target"]+=1;continue
            replacement={};fail=None
            for j in stars[remove]:
                if j in common: continue
                old=faces[j];new=tuple(keep if v==remove else v for v in old)
                n0,n1=normal(p,old),normal(p,new);l0,l1=dot(n0,n0),dot(n1,n1)
                if l1<=EPS**2 or dot(n0,n1)<normal_cos*sqrt(l0*l1): fail="geometry";break
                for channel in (uv,uv2):
                    if channel is None:continue
                    before,after=uv_area(channel,old),uv_area(channel,new)
                    if abs(after)<=EPS or before*after<=0:fail="uv";break
                if fail:break
                replacement[j]=new
            if fail: rejected[fail]+=1;continue
            trial=[replacement.get(j,t) for j,t in enumerate(faces) if j not in common]
            try:validate(p,uv,trial)
            except ValueError:rejected["topology"]+=1;continue
            _,bd,newchi=topology(trial)
            if bd!=boundary or newchi!=chi:rejected["boundary_or_euler"]+=1;continue
            if not original_locked <= {v for t in trial for v in t}:
                rejected["locked_row_lost"]+=1;continue
            locked_destinations+=int(keep in locked)
            faces=trial;accepted+=1;changed=True;break
        if not changed:break
    validate(p,uv,faces)
    if uv2 is not None:validate(p,uv2,faces)
    return {"status":"PASS" if len(faces)==target else "BLOCKED","reason":None if len(faces)==target else reason,
            "original_triangles":len(original),"target":target,"triangles":len(faces),
            "indices":[v for t in faces for v in t],"accepted_collapses":accepted,"attempts":attempts,
            "rejected_attempts":dict(rejected),"boundary_edges":len(boundary),"euler":chi,
            "locked_destination_collapses":locked_destinations,"protected_rows":len(original_locked)}
