"""Chart-bound planning experiment. No texture or mesh is modified."""
import math, json, zipfile, sys
from collections import defaultdict, Counter
from pathlib import Path

def charts(rows,res=2048):
    out=[]
    for s,r in enumerate(rows):
        p=list(zip(*[iter(r['p'])]*3));uv=list(zip(*[iter(r['uv'])]*2));faces=list(zip(*[iter(r['ids'])]*3));parent=list(range(len(faces)));edges=defaultdict(list)
        def find(i):
            while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
            return i
        for i,f in enumerate(faces):
            corners=[p[k]+uv[k] for k in f]
            for a,b in zip(corners,corners[1:]+corners[:1]):edges[tuple(sorted((a,b)))].append(i)
        for e in edges.values():
            if len(e)==2:
                a,b=map(find,e);parent[max(a,b)]=min(a,b)
        bounds={}
        for i,f in enumerate(faces):
            k=find(i);q=[uv[v] for v in f];a=[min(v[d] for v in q) for d in (0,1)];b=[max(v[d] for v in q) for d in (0,1)]
            if k in bounds:
                c,d=bounds[k];a=list(map(min,a,c));b=list(map(max,b,d))
            bounds[k]=(a,b)
        for k,(a,b) in sorted(bounds.items()):
            lo=[math.floor(v*res) for v in a];hi=[math.ceil(v*res) for v in b]
            out.append((s,k,max(1,hi[0]-lo[0]),max(1,hi[1]-lo[1])))
    return out

def bytes_mips(w,h,depth,bc=False):
    total=0
    for _ in range(depth+1):
        # Five separate RGBA8 maps or five BC5/BC7 maps, 16 bytes per block.
        total+=5*(math.ceil(w/4)*math.ceil(h/4)*16 if bc else w*h*4)
        if w==h==1:break
        w,h=max(1,w//2),max(1,h//2)
    return total

def pack(bounds,depth=2,bc=False,page=1024,limit=256):
    if not 0<=depth<=6 or page&(page-1) or page<64 or limit<1:raise ValueError('invalid options')
    unit=(4 if bc else 1)*2**depth;guard=unit
    align=lambda n:((n+unit-1)//unit)*unit
    tiles=[(s,k,align(w+2*guard),align(h+2*guard)) for s,k,w,h in bounds]
    # Large charts get dedicated size-bucket layers; others packed into pages.
    dedicated=[]; shelves=[]; placed=[]
    for s,k,w,h in sorted(tiles,key=lambda q:(-q[3],-q[2],q[0],q[1])):
        if max(w,h)>page//2:
            ww=1<<(w-1).bit_length();hh=1<<(h-1).bit_length()
            dedicated.append((s,k,ww,hh));continue
        found=False
        for i,sh in enumerate(shelves):
            for row in sh:
                y,rh,x=row
                if h<=rh and x+w<=page:
                    placed.append((s,k,i,x,y,w,h));row[2]+=w;found=True;break
            if found:break
            y=sum(r[1] for r in sh)
            if y+h<=page:
                sh.append([y,h,w]);placed.append((s,k,i,0,y,w,h));found=True;break
        if not found:
            i=len(shelves);shelves.append([[0,h,w]]);placed.append((s,k,i,0,0,w,h))
    # Independent pairwise collision and alignment certificate.
    for i,a in enumerate(placed):
        _,_,p,x,y,w,h=a
        assert all(v%unit==0 for v in (x,y,w,h)) and x+w<=page and y+h<=page
        for b in placed[:i]:
            _,_,q,X,Y,W,H=b
            assert p!=q or x+w<=X or X+W<=x or y+h<=Y or Y+H<=y
    assert len(placed)+len(dedicated)==len(bounds)
    groups=Counter((w,h) for _,_,w,h in dedicated)
    if shelves:groups[(page,page)]+=len(shelves)
    cost=sum(n*bytes_mips(w,h,depth,bc) for (w,h),n in groups.items())
    return {'charts':len(bounds),'depth':depth,'bc':bc,'page':page,'guard':guard,'pages':len(shelves),'isolated':len(dedicated),'buckets':len(groups),'array_batches':sum(math.ceil(n/limit) for n in groups.values()),'bytes':cost,'MiB':cost/2**20,'certificate':'aligned disjoint rectangles, guard >= 2**depth; BC blocks isolated if custom mip generation + LOD clamp; not anisotropic proof'}

def main():
    out=[]
    for f in sys.argv[1:]:
        with zipfile.ZipFile(f) as z:
            for lod in (1,2):
                b=charts(json.loads(z.read(f'current-normal-transfer/transfer-0-{lod}/lit/self-a/frame-audit.json')))
                out.append({'family':Path(f).stem.split('-')[-1],'lod':lod,'alternatives':[pack(b,d,bc,p) for d in (1,2,3) for bc in (False,True) for p in (512,1024,2048)]})
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
