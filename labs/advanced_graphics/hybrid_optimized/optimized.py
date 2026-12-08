"""AGL-003.2: block-aligned compiler and compact channel formats."""
import numpy as np
from collections import defaultdict
def layout(charts,depth=2,page=1024):
    if not 0<=depth<=5 or page<64 or page&(page-1):raise ValueError("layout options")
    unit=4*2**depth;g=unit;shelves=[];groups=defaultdict(list);result=[]
    align=lambda n:((n+unit-1)//unit)*unit
    tiles=[]
    for c in charts:
        x,y,X,Y=c["box"];tiles.append((align(X-x+2*g),align(Y-y+2*g),c))
    for w,h,c in sorted(tiles,key=lambda a:(-a[1],-a[0],a[2]["chart"])):
        if max(w,h)>page//2:
            shape=(1<<(w-1).bit_length(),1<<(h-1).bit_length())
            i=len(groups[shape]);groups[shape].append([]);x=y=0
        else:
            shape=(page,page);found=False
            for i,sh in shelves:
                for r in sh:
                    if h<=r[1] and r[2]+w<=page:
                        x,y=r[2],r[0];r[2]+=w;found=True;break
                if found:break
                y=sum(r[1] for r in sh)
                if y+h<=page:x=0;sh.append([y,h,w]);found=True;break
            if not found:
                i=len(groups[shape]);shelves.append((i,[[0,h,w]]));groups[shape].append([]);x=y=0
        t={**c,"shape":list(shape),"layer":i,"rect":[x,y,w,h],"guard":g}
        groups[shape][i].append(t);result.append(t)
    certify(groups,depth)
    return result,groups
def certify(groups,depth):
    for (W,H),layers in groups.items():
        for tiles in layers:
            for m in range(depth+1):
                w,h=W>>m,H>>m
                if w%4 or h%4:raise ValueError("unaligned page")
                mask=np.zeros((h//4,w//4),bool)
                for t in tiles:
                    x,y,tw,th=t["rect"]
                    if any(v%(4<<m) for v in (x,y,tw,th)):raise ValueError("unaligned tile")
                    x,y,tw,th=[v>>(m+2) for v in (x,y,tw,th)]
                    if min(x,y)<0 or x+tw>w//4 or y+th>h//4:raise ValueError("out of bounds")
                    v=mask[y:y+th,x:x+tw]
                    if v.any():raise ValueError("cross-chart BC block")
                    v[:]=True
    return True
def pack_orm(ao,roughness,metallic):
    if ao.shape!=roughness.shape or ao.shape!=metallic.shape:raise ValueError("shape")
    return np.stack((ao[...,0],roughness[...,0],metallic[...,0],np.full(ao.shape[:2],255,np.uint8)),axis=-1)
def pack_rg8(normal):
    # Encode normalized XY; reject below-hemisphere source normals.
    v=normal[...,:3].astype(np.float64)/127.5-1
    length=np.linalg.norm(v,axis=-1)
    active=normal[...,3]>127
    if np.any((length<=1e-8)&active) or np.any((v[...,2]<0)&active):raise ValueError("invalid normal")
    v[active]/=length[active,None]
    q=np.rint(np.clip(v[...,:2]*.5+.5,0,1)*255).astype(np.uint8)
    return q
def rg8_error(normal,rg):
    v=normal[...,:3].astype(np.float64)/127.5-1
    active=normal[...,3]>127
    v=v[active];v/=np.linalg.norm(v,axis=-1,keepdims=True)
    xy=rg[active].astype(np.float64)/127.5-1
    z=np.sqrt(np.maximum(0,1-np.sum(xy*xy,axis=1)))
    q=np.column_stack((xy,z));q/=np.linalg.norm(q,axis=-1,keepdims=True)
    e=np.degrees(np.arccos(np.clip(np.sum(v*q,axis=-1),-1,1)))
    return float(e.max()) if len(e) else 0.,int(np.sum(e>1.5))
