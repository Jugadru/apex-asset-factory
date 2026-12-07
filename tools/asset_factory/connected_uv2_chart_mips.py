"""Chart-owned padding and conservative mip pyramid, in linear color space."""
import numpy as np
from asset_factory.legacy_authored_chain import require

def chart_ids(part):
    parent=list(range(len(part["faces"])));edges={}
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for fi,f in enumerate(part["faces"]):
        corners=[tuple(part["positions"][i])+tuple(part["uv2"][i]) for i in f]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            edges.setdefault(tuple(sorted((a,b))),[]).append(fi)
    for ids in edges.values():
        if len(ids)==2:
            a,b=map(root,ids)
            if a!=b:parent[max(a,b)]=min(a,b)
    roots=[root(i) for i in range(len(parent))]
    remap={v:i+1 for i,v in enumerate(sorted(set(roots)))}
    return [remap[v] for v in roots]

def padding_plan(labels,radius=2):
    h,w=labels.shape
    require(np.any(labels>0),"empty atlas")
    dest=labels.copy()
    yy,xx=np.indices(labels.shape,dtype=np.int32)
    sy=yy.copy();sx=xx.copy()
    best=np.full(labels.shape,10000,np.int32);best[labels>0]=0
    tie=np.zeros(labels.shape,bool)
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            d=dx*dx+dy*dy
            if not 0<d<=radius*radius:continue
            y0=max(0,-dy);y1=min(h,h-dy);x0=max(0,-dx);x1=min(w,w-dx)
            a=np.s_[y0:y1,x0:x1];b=np.s_[y0+dy:y1+dy,x0+dx:x1+dx]
            donor=labels[b]
            eligible=(labels[a]==0)&(donor>0)
            closer=eligible&(d<best[a]);equal=eligible&(d==best[a])
            tie[a]|=equal&(dest[a]!=donor)
            best[a][closer]=d;dest[a][closer]=donor[closer]
            sy[a][closer]=yy[b][closer];sx[a][closer]=xx[b][closer];tie[a][closer]=False
    dest[tie]=0
    added=(labels==0)&(dest>0)
    require(np.array_equal(dest[labels>0],labels[labels>0]) and np.array_equal(labels[sy[added],sx[added]],dest[added]),"padding ownership drift")
    return dest,sy,sx,{"radius_px":radius,"added":int(added.sum()),"unassigned_equal_distance_conflicts":int(tie.sum())}

def pad(image,labels,dest,sy,sx):
    require(image.shape[:2]==labels.shape and np.all(image[labels>0,3]>.5),"cannot pad missing source texels")
    result=np.zeros_like(image)
    valid=dest>0
    result[valid]=image[sy[valid],sx[valid]]
    require(np.array_equal(result[labels>0],image[labels>0]),"padding changed owned texel")
    return result

def mip_step(image,labels,normal=False):
    h,w=labels.shape
    require(h%2==w%2==0,"mip extent")
    l=labels.reshape(h//2,2,w//2,2).transpose(0,2,1,3).reshape(h//2,w//2,4)
    p=image.reshape(h//2,2,w//2,2,4).transpose(0,2,1,3,4).reshape(h//2,w//2,4,4)
    valid=l>0
    lo=np.min(np.where(valid,l,np.iinfo(np.int32).max),axis=2);hi=l.max(axis=2)
    mixed=np.any(l==-1,axis=2)|((hi>0)&(lo!=hi))
    out_labels=np.where(mixed,-1,np.maximum(hi,0)).astype(np.int32)
    out=np.sum(p*valid[...,None],axis=2)/np.maximum(valid.sum(axis=2),1)[...,None]
    out[out_labels<=0]=0
    if normal:
        good=out_labels>0
        vec=out[good,:3]*2-1;length=np.linalg.norm(vec,axis=1)
        require(np.all(length>1e-8),"mip normal cancellation")
        out[good,:3]=vec/length[:,None]*.5+.5
    return out.astype(np.float32),out_labels,{"mixed_chart_blocks":int(mixed.sum()),"valid_pixels":int((out_labels>0).sum())}

def controls():
    l=np.zeros((8,8),np.int32);l[2,1]=1;l[2,5]=2
    image=np.zeros((8,8,4),np.float32);image[2,1]=(1,0,0,1);image[2,5]=(0,1,0,1)
    dest,sy,sx,r=padding_plan(l)
    require(dest[2,3]==0 and r["unassigned_equal_distance_conflicts"]>0,"padding tie control")
    p=pad(image,l,dest,sy,sx)
    require(np.all(p[dest==1]==image[2,1]) and np.all(p[dest==2]==image[2,5]),"padding bleed control")
    l=np.array([[1,2],[1,2]],np.int32)
    _,labels,r=mip_step(np.ones((2,2,4),np.float32),l)
    require(labels[0,0]==-1 and r["mixed_chart_blocks"]==1,"mip mixed chart rejection")
    _,labels,r=mip_step(np.ones((2,2,4),np.float32),np.array([[-1,3],[3,3]],np.int32))
    require(labels[0,0]==-1 and r["mixed_chart_blocks"]==1,"inherited mip conflict rejection")
