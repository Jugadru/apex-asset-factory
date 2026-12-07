"""AGL-003.1: experimental chart-owned compiler, PNG/Godot top-left UV."""
import numpy as np
from scipy.ndimage import distance_transform_edt
from collections import defaultdict
import json, zipfile, io, sys, hashlib
from pathlib import Path
from PIL import Image
CHANNELS=('albedo','roughness','metallic','ao','normal')
def chart_raster(rows,res=2048):
    labels=np.zeros((res,res),np.int32); interior=np.zeros_like(labels,bool); charts=[]; conflicts=0; boundary_conflicts=0
    for s,row in enumerate(rows):
        p=np.asarray(row['p']).reshape(-1,3);uv=np.asarray(row['uv']).reshape(-1,2);faces=np.asarray(row['ids']).reshape(-1,3)
        parent=list(range(len(faces)));edges=defaultdict(list)
        def root(i):
            while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
            return i
        for i,f in enumerate(faces):
            corners=[tuple(p[k])+tuple(uv[k]) for k in f]
            for a,b in zip(corners,corners[1:]+corners[:1]):edges[tuple(sorted((a,b)))].append(i)
        for ids in edges.values():
            if len(ids)==2:
                a,b=map(root,ids);parent[max(a,b)]=min(a,b)
        groups=defaultdict(list)
        for i in range(len(faces)):groups[root(i)].append(i)
        for _,ids in sorted(groups.items()):
            chart=len(charts)+1;points=uv[faces[ids]]*res
            lo=np.maximum(0,np.floor(points.min(axis=(0,1))).astype(int));hi=np.minimum(res,np.ceil(points.max(axis=(0,1))).astype(int))
            if np.any(hi<=lo):raise ValueError('empty chart bounds')
            charts.append({'chart':chart,'surface':s,'faces':ids,'box':[*lo.tolist(),*hi.tolist()]})
            for pp in points:
                a,b,c=pp;u=b-a;v=c-a;det=u[0]*v[1]-u[1]*v[0]
                if abs(det)<=1e-10:raise ValueError('degenerate UV')
                low=np.maximum(0,np.floor(pp.min(axis=0)).astype(int));high=np.minimum(res-1,np.ceil(pp.max(axis=0)).astype(int))
                x,y=np.meshgrid(np.arange(low[0],high[0]+1)+.5,np.arange(low[1],high[1]+1)+.5)
                wb=((x-a[0])*v[1]-(y-a[1])*v[0])/det;wc=(u[0]*(y-a[1])-u[1]*(x-a[0]))/det;wa=1-wb-wc
                inside=(wa>=0)&(wb>=0)&(wc>=0);intr=inside.copy()
                for w,e in ((wa,c-b),(wb,c-a),(wc,b-a)):intr &= w*abs(det)>.25*np.linalg.norm(e)
                yy,xx=np.nonzero(inside);yy+=low[1];xx+=low[0]
                old=labels[yy,xx];boundary_conflicts+=int(np.count_nonzero((old!=0)&(old!=chart)));conflicts+=int(np.count_nonzero((old!=0)&(old!=chart)&intr[inside]&interior[yy,xx]));interior[yy,xx]|=intr[inside]
                free=old==0;labels[yy[free],xx[free]]=chart
    return labels,charts,conflicts,boundary_conflicts

def layout(charts,depth=2,page=1024):
    unit=2**depth;g=unit;shelves=[];groups=defaultdict(list);result=[];shared=(page,page)
    align=lambda x:((x+unit-1)//unit)*unit
    tiles=[]
    for c in charts:
        x,y,X,Y=c['box'];tiles.append((align(X-x+2*g),align(Y-y+2*g),c))
    for w,h,c in sorted(tiles,key=lambda x:(-x[1],-x[0],x[2]['chart'])):
        if max(w,h)>page//2:
            shape=(1<<(w-1).bit_length(),1<<(h-1).bit_length());i=len(groups[shape]);groups[shape].append([]);x=y=0
        else:
            shape=shared;found=False
            for i,sh in shelves:
                for r in sh:
                    if h<=r[1] and r[2]+w<=page:x,y=r[2],r[0];r[2]+=w;found=True;break
                if found:break
                y=sum(r[1] for r in sh)
                if y+h<=page:x=0;sh.append([y,h,w]);found=True;break
            if not found:
                i=len(groups[shape]);shelves.append((i,[[0,h,w]]));groups[shape].append([]);x=y=0
        t={**c,'shape':list(shape),'layer':i,'rect':[x,y,w,h],'guard':g};groups[shape][i].append(t);result.append(t)
    return result,groups

def reduce_tile(a,channel):
    h,w=a.shape[:2];q=a.astype(np.float64)/255
    if channel=='albedo':q[...,:3]=np.where(q[...,:3]<=.04045,q[...,:3]/12.92,((q[...,:3]+.055)/1.055)**2.4)
    q=q.reshape(h//2,2,w//2,2,4).mean(axis=(1,3))
    if channel=='normal':
        v=q[...,:3]*2-1;n=np.linalg.norm(v,axis=-1,keepdims=True)
        if np.any(n<=1e-8):raise ValueError('normal cancellation')
        q[...,:3]=v/n*.5+.5
    if channel=='albedo':q[...,:3]=np.where(q[...,:3]<=.0031308,12.92*q[...,:3],1.055*q[...,:3]**(1/2.4)-.055)
    return np.rint(np.clip(q,0,1)*255).astype(np.uint8)

def compile_group(shape,tiles,labels,maps,depth):
    W,H=shape;levels={c:[np.zeros((H>>l,W>>l,4),np.uint8) for l in range(depth+1)] for c in maps};used=[np.zeros((H>>l,W>>l),bool) for l in range(depth+1)];count=0
    for t in tiles:
        x,y,w,h=t['rect'];x0,y0,x1,y1=t['box'];g=t['guard'];own=labels[y0:y1,x0:x1]==t['chart'];yy,xx=np.nonzero(own)
        if not len(yy):raise ValueError('chart without owned texels')
        mask=np.zeros((h,w),bool);mask[yy+g,xx+g]=True
        donor=distance_transform_edt(~mask,return_distances=False,return_indices=True);count+=len(yy)
        for ci,c in enumerate(maps):
            a=np.zeros((h,w,4),np.uint8);a[yy+g,xx+g]=maps[c][yy+y0,xx+x0];a=a[donor[0],donor[1]]
            if not np.array_equal(a[yy+g,xx+g],maps[c][yy+y0,xx+x0]):raise ValueError('source changed')
            for l in range(depth+1):
                xx0,yy0=x>>l,y>>l;hh,ww=a.shape[:2];r=np.s_[yy0:yy0+hh,xx0:xx0+ww]
                if ci==0:
                    if used[l][r].any():raise ValueError('tile overlap')
                    used[l][r]=True
                levels[c][l][r]=a
                if l<depth:a=reduce_tile(a,c)
    return levels,count

def load_pair(z,lod):
    p=f'current-normal-transfer/transfer-0-{lod}/';rows=json.loads(z.read(p+'lit/self-a/frame-audit.json'));receipt=json.loads(z.read(p+'a/output/receipt.json'));maps={}
    for c in CHANNELS:
        f=p+'a/output/normal.png' if c=='normal' else f'current-detail-transfer/transfer-0-{lod}/a/output/{c}.png'
        maps[c]=np.array(Image.open(io.BytesIO(z.read(f))).convert('RGBA'))
    return rows,receipt,maps

def main():
    for f in sys.argv[1:]:
        with zipfile.ZipFile(f) as z:
            for lod in (1,2):
                rows,r,maps=load_pair(z,lod);labels,charts,conflicts,boundary=chart_raster(rows);mask=maps['normal'][...,3]>127;print(Path(f).stem,lod,len(charts),r['chart_count'],int(mask.sum()),int((labels>0).sum()),int((mask&(labels==0)).sum()),int((~mask&(labels>0)).sum()),conflicts,boundary,flush=True)
if __name__=='__main__':main()
