"""Experimental chart-isolated layers; no production asset mutation."""
from collections import deque
import numpy as np

def power2(n):
    return 1 << (int(n)-1).bit_length()

def plan(labels, mip_depth=2, max_side=2048, budget_bytes=512*1024*1024, channels=5):
    labels=np.asarray(labels)
    if labels.ndim!=2 or labels.dtype.kind not in 'iu' or np.any(labels<0) or not 0<=mip_depth<=10 or channels<1:
        raise ValueError('invalid layer plan input')
    # A conservative base-space guard request; NOT a standalone sampling proof.
    guard=max(2,2**mip_depth)
    charts={}
    y,x=np.nonzero(labels)
    for yy,xx,c in zip(y.tolist(),x.tolist(),labels[y,x].tolist()):
        if c in charts:
            a=charts[c];a[0]=min(a[0],xx);a[1]=min(a[1],yy);a[2]=max(a[2],xx+1);a[3]=max(a[3],yy+1)
        else:charts[c]=[xx,yy,xx+1,yy+1]
    if not charts:raise ValueError('empty atlas')
    groups={};cost=0;rows=[]
    for c,(x0,y0,x1,y1) in sorted(charts.items()):
        w=power2(x1-x0+2*guard);h=power2(y1-y0+2*guard)
        if max(w,h)>max_side:raise ValueError('layer extent budget')
        key=(w,h);idx=groups.get(key,0);groups[key]=idx+1
        n=0;ww,hh=w,h
        while True:
            n+=ww*hh
            if ww==hh==1:break
            ww=max(1,ww//2);hh=max(1,hh//2)
        cost+=n*4*channels
        rows.append({'chart':c,'box':[x0,y0,x1,y1],'size':[w,h],'guard':guard,'layer':idx,'uv_scale':[labels.shape[1]/w,labels.shape[0]/h],'uv_bias':[(guard-x0)/w,(guard-y0)/h]})
    if cost>budget_bytes:raise ValueError('layer byte budget')
    return {'charts':rows,'groups':[{ 'size':list(k),'layers':v} for k,v in sorted(groups.items())],'rgba8_mip_bytes':cost,'channels':channels,'guard':guard}

def extend_layer(image,labels,row):
    """Deterministic Manhattan nearest donor (ties by row-major source order)."""
    image=np.asarray(image);labels=np.asarray(labels)
    if image.shape[:2]!=labels.shape or image.ndim!=3 or image.shape[2]!=4 or not np.isfinite(image).all():raise ValueError('invalid image')
    x0,y0,x1,y1=row['box'];w,h=row['size'];g=row['guard']
    own=labels[y0:y1,x0:x1]==row['chart']
    yy,xx=np.nonzero(own)
    if not len(yy):raise ValueError('missing chart')
    out=np.zeros((h,w,4),image.dtype);seen=np.zeros((h,w),bool)
    q=deque()
    for y,x in zip(yy.tolist(),xx.tolist()):
        a,b=y+g,x+g;out[a,b]=image[y+y0,x+x0];seen[a,b]=True;q.append((a,b))
    while q:
        y,x=q.popleft()
        for a,b in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
            if 0<=a<h and 0<=b<w and not seen[a,b]:
                seen[a,b]=True;out[a,b]=out[y,x];q.append((a,b))
    if not seen.all() or not np.array_equal(out[yy+g,xx+g],image[yy+y0,xx+x0]):raise ValueError('layer coverage or source drift')
    return out

def mip_chain(layer,normal=False):
    a=np.asarray(layer,dtype=np.float64)
    if a.ndim!=3 or a.shape[2]!=4 or not np.isfinite(a).all() or min(a.shape[:2])<1 or any(d&(d-1) for d in a.shape[:2]):raise ValueError('invalid mip input')
    result=[a.copy()]
    while a.shape[:2]!=(1,1):
        h,w=a.shape[:2];dy=min(h,2);dx=min(w,2)
        a=a.reshape(h//dy,dy,w//dx,dx,4).mean(axis=(1,3))
        if normal:
            v=a[...,:3]*2-1;n=np.linalg.norm(v,axis=-1,keepdims=True)
            if np.any(n<=1e-8):raise ValueError('normal cancellation')
            a[...,:3]=v/n*.5+.5
        result.append(a.copy())
    return result
