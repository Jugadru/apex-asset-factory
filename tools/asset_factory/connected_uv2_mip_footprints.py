"""AGL-002 conservative footprint auditor, extended for adjacent mip filtering."""
import numpy as np

def reduce_footprints(labels, complete=None):
    labels=np.asarray(labels,dtype=np.int64)
    if labels.ndim!=2 or min(labels.shape)<2 or any(d%2 for d in labels.shape) or np.any(labels < -1):
        raise ValueError("invalid footprint grid")
    if complete is None:complete=labels>0
    complete=np.asarray(complete,dtype=bool)
    if complete.shape!=labels.shape or np.any(complete & (labels<=0)):
        raise ValueError("invalid complete mask")
    h,w=labels.shape
    q=labels.reshape(h//2,2,w//2,2).transpose(0,2,1,3).reshape(h//2,w//2,4)
    c=complete.reshape(h//2,2,w//2,2).transpose(0,2,1,3).reshape(h//2,w//2,4)
    hi=q.max(axis=2)
    lo=np.where(q>0,q,np.iinfo(np.int64).max).min(axis=2)
    mixed=np.any(q==-1,axis=2)|((hi>0)&(lo!=hi))
    out=np.where(mixed,-1,np.maximum(hi,0))
    return out,(out>0)&c.all(axis=2)

def bilinear_safe(labels,complete,uv,owners):
    labels=np.asarray(labels);complete=np.asarray(complete,dtype=bool)
    uv=np.asarray(uv,dtype=np.float64);owners=np.asarray(owners)
    if (labels.ndim!=2 or min(labels.shape)<1 or complete.shape!=labels.shape or
        uv.ndim!=2 or uv.shape[1]!=2 or owners.shape!=(len(uv),) or
        not np.isfinite(uv).all() or np.any(uv<0) or np.any(uv>1) or np.any(owners<=0)):
        raise ValueError("invalid bilinear query")
    h,w=labels.shape
    base=np.floor(uv*np.array([w,h])-.5).astype(np.int64)
    good=np.ones(len(uv),dtype=bool)
    for dx,dy in ((0,0),(0,1),(1,0),(1,1)):
        x=np.clip(base[:,0]+dx,0,w-1);y=np.clip(base[:,1]+dy,0,h-1)
        good&=(labels[y,x]==owners)&complete[y,x]
    return good

def trilinear_safe(fine,fine_complete,coarse,coarse_complete,uv,owners):
    if tuple(np.asarray(fine).shape)!=tuple(2*x for x in np.asarray(coarse).shape):
        raise ValueError("nonadjacent mip levels")
    return bilinear_safe(fine,fine_complete,uv,owners)&bilinear_safe(coarse,coarse_complete,uv,owners)

def audit_pyramid(labels,padded,limit=32768):
    if labels.shape!=padded.shape or not np.array_equal(labels[labels>0],padded[labels>0]) or limit<1:
        raise ValueError("padding ownership drift")
    h,w=labels.shape
    owned=np.flatnonzero(labels.ravel()>0)
    if not len(owned):raise ValueError("empty atlas")
    stride=max(1,(len(owned)+limit-1)//limit)
    ids=owned[::stride];y,x=np.divmod(ids,w)
    uv=np.column_stack(((x+.5)/w,(y+.5)/h));owners=labels[y,x]
    a=padded;c=a>0;previous=None;levels=[]
    while True:
        safe=bilinear_safe(a,c,uv,owners)
        levels.append({"level":len(levels),"size":list(a.shape),"conflict_blocks":int((a==-1).sum()),"complete_blocks":int(c.sum()),"bilinear_safe":int(safe.sum()),"trilinear_with_previous_safe":None if previous is None else int((safe&previous).sum())})
        if a.shape==(1,1):break
        previous=safe;a,c=reduce_footprints(a,c)
    return {"samples":len(ids),"owned_texels":len(owned),"stride":stride,"levels":levels,"scope":"base texel centers, conservative clamp bilinear/trilinear; not runtime qualification"}

def controls():
    a=np.array([[1,2,3,3],[1,2,3,3],[3,3,3,3],[3,3,3,3]])
    b,c=reduce_footprints(a);d,f=reduce_footprints(b,c)
    assert b[0,0]==-1 and d.item()==-1 and not f.item()
    a=np.ones((8,8),np.int32);r=audit_pyramid(a,a)
    assert [x["bilinear_safe"] for x in r["levels"]]==[64]*4
    assert [x["trilinear_with_previous_safe"] for x in r["levels"]]==[None,64,64,64]
    a[:,4:]=2;r=audit_pyramid(a,a)
    assert r["levels"][-1]["conflict_blocks"]==1 and r["levels"][-1]["trilinear_with_previous_safe"]==0
    a=np.ones((4,4),int);a[0,0]=2;b,c=reduce_footprints(a)
    assert not trilinear_safe(a,a>0,b,c,[[.375,.375]],[1]).item()
    rng=np.random.default_rng(20261207)
    for _ in range(128):
        base=rng.integers(0,5,size=(16,16),dtype=np.int64);a=base;c=a>0
        for level in range(1,5):
            a,c=reduce_footprints(a,c);step=2**level
            for y,x in np.ndindex(a.shape):
                q=base[y*step:(y+1)*step,x*step:(x+1)*step]
                owners=set(q.ravel())-{0}
                assert a[y,x]==(-1 if len(owners)>1 else next(iter(owners),0))
                assert c[y,x]==(len(owners)==1 and bool(np.all(q>0)))
