"""Experimental same-count diagonal flips for stock LOD UV defects.

Only indices change. No deletion, vertex movement or global UV overlap claim.
All accepted flips preserve the stock boundary and connectivity Euler count.
A successful result is a diagnostic candidate, not authored LOD certification.
"""
from collections import Counter, defaultdict
from math import sqrt, isfinite
from asset_factory.uv_guard import EPS, edges, topology, normal, dot, uv_area, validate


def faces_from_indices(ids):
    if not ids or len(ids)%3:
        raise ValueError("invalid index count")
    return [tuple(ids[i:i+3]) for i in range(0,len(ids),3)]


def structural(p, faces):
    if not faces or any(len(v)!=3 or not all(map(isfinite,v)) for v in p):
        raise ValueError("invalid positions")
    seen=set()
    winding=Counter()
    for t in faces:
        if len(t)!=3 or len(set(t))!=3 or any(type(i)!=int or not 0<=i<len(p) for i in t):
            raise ValueError("invalid triangle")
        key=tuple(sorted(t))
        if key in seen:
            raise ValueError("duplicate triangle")
        seen.add(key)
        n=normal(p,t)
        if dot(n,n)<=EPS**2:
            raise ValueError("geometric degeneracy")
        winding.update((t[i],t[(i+1)%3]) for i in range(3))
    if any(n>1 for n in winding.values()) or any(n>2 for n in topology(faces)[0].values()):
        raise ValueError("nonmanifold or inconsistent winding")


def bad_uv(channels, t):
    return any(abs(uv_area(uv,t))<=EPS for uv in channels)


def safe_patch(p, channels, old, new, normal_cos):
    before=[normal(p,t) for t in old]
    after=[normal(p,t) for t in new]
    for n in after:
        for o in before:
            nn,oo=dot(n,n),dot(o,o)
            if nn<=EPS**2 or dot(n,o)<normal_cos*sqrt(nn*oo):
                return False
    for uv in channels:
        a,b=(uv_area(uv,t) for t in old)
        c,d=(uv_area(uv,t) for t in new)
        if abs(c)<=EPS or abs(d)<=EPS or c*d<=0:
            return False
        # Require compatible orientation wherever it was defined before.
        if any(abs(x)>EPS and x*c<=0 for x in (a,b)):
            return False
        if abs((a+b)-(c+d))>max(EPS,abs(a+b)*1e-9):
            return False
    return True


def repair(p, uv, ids, *, uv2=None, normal_cos=.8, max_flips=256, max_attempts=4096):
    faces=faces_from_indices(ids)
    channels=[uv] if uv2 is None else [uv,uv2]
    if any(len(c)!=len(p) or any(len(x)!=2 or not all(map(isfinite,x)) for x in c) for c in channels):
        raise ValueError("invalid UV arrays")
    if not 0<=normal_cos<=1 or type(max_flips)!=int or max_flips<1 or type(max_attempts)!=int or max_attempts<1:
        raise ValueError("invalid limits")
    structural(p,faces)
    _,boundary,chi=topology(faces)
    used={v for t in faces for v in t}
    original_count=len(faces)
    initial=sum(bad_uv(channels,t) for t in faces)
    accepted=attempts=0
    rejected=Counter()
    reason="no safe diagonal"
    while True:
        defective=[i for i,t in enumerate(faces) if bad_uv(channels,t)]
        if not defective:
            reason=None
            break
        if accepted>=max_flips or attempts>=max_attempts:
            reason="work budget"
            break
        incidence=defaultdict(list)
        for i,t in enumerate(faces):
            for e in edges(t):
                incidence[e].append(i)
        changed=False
        for i in defective:
            t=faces[i]
            for k in range(3):
                if attempts>=max_attempts:
                    reason="work budget"
                    break
                a,b,c=t[k],t[(k+1)%3],t[(k+2)%3]
                shared=incidence[tuple(sorted((a,b)))]
                if len(shared)!=2:
                    continue
                j=next(x for x in shared if x!=i)
                other=faces[j]
                if not any(other[l]==b and other[(l+1)%3]==a for l in range(3)):
                    rejected["winding"]+=1
                    continue
                d=next(x for x in other if x not in (a,b))
                attempts+=1
                if c==d or tuple(sorted((c,d))) in incidence:
                    rejected["existing diagonal"]+=1
                    continue
                # Old triangles (a,b,c) and (b,a,d); new diagonal c--d.
                new=((c,a,d),(c,d,b))
                if not safe_patch(p,channels,(t,other),new,normal_cos):
                    rejected["patch geometry or UV"]+=1
                    continue
                trial=list(faces)
                trial[i],trial[j]=new
                try:
                    structural(p,trial)
                except ValueError:
                    rejected["topology"]+=1
                    continue
                if topology(trial)[1:]!=(boundary,chi) or {v for f in trial for v in f}!=used:
                    rejected["boundary or rows"]+=1
                    continue
                faces=trial
                accepted+=1
                changed=True
                break
            if changed or attempts>=max_attempts:
                break
        if not changed:
            break
    remaining=sum(bad_uv(channels,t) for t in faces)
    if remaining==0:
        for channel in channels:
            validate(p,channel,faces)
    return {"status":"PASS" if remaining==0 else "BLOCKED","reason":reason,
            "triangles":original_count,"initial_bad":initial,"remaining_bad":remaining,
            "flips":accepted,"attempts":attempts,"rejected":dict(rejected),
            "indices":[v for t in faces for v in t]}
