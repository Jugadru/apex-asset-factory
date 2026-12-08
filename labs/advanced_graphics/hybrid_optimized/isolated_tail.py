"""Independent per-level chart mip tails; no source-atlas neighbors.
Experimental, not production: levels 3..6, size-adaptive terminal level,
global texel lattice, disjoint 4x4 blocks, masked area filtering and own-edge extension.
"""
import io,json,zipfile,sys,hashlib
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"baseline"))
sys.path.insert(0,str(HERE.parent/"hybrid_compiler"))
from hybrid_compile import chart_raster
from optimized import pack_orm,pack_rg8,rg8_error
PAGE=512
GUARD=4
LEVELS=(3,4,5,6)
CHANNELS=("albedo","roughness","metallic","ao","normal")
def srgb_to_linear(a):
    return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def linear_to_srgb(a):
    return np.where(a<=.0031308,12.92*a,1.055*np.maximum(a,0)**(1/2.4)-.055)
def terminal(box):
    x,y,X,Y=box
    if min(X-x,Y-y)<1:raise ValueError("invalid box")
    return min(6,max(3,int(np.ceil(np.log2(max(X-x,Y-y))))))
def tile_bounds(box,level):
    x,y,X,Y=box;s=1<<level
    return (x//s,y//s,(X+s-1)//s,(Y+s-1)//s)
def aligned(v):return ((v+3)//4)*4
def pack(tiles,page=PAGE):
    shelves=[];placed=[]
    for t in sorted(tiles,key=lambda t:(-t["h"],-t["w"],t["id"],t["level"])):
        w,h=t["w"],t["h"]
        if min(w,h)<=0 or max(w,h)>page or w%4 or h%4:raise ValueError("tile extent")
        found=False
        for layer,rows in enumerate(shelves):
            for r in rows:
                if h<=r[1] and r[2]+w<=page:x,y=r[2],r[0];r[2]+=w;found=True;break
            if found:break
            y=sum(r[1] for r in rows)
            if y+h<=page:x=0;rows.append([y,h,w]);found=True;break
        if not found:
            layer=len(shelves);shelves.append([[0,h,w]]);x=y=0
        placed.append({**t,"layer":layer,"x":x,"y":y})
    occupied=np.zeros((len(shelves),page//4,page//4),bool)
    for t in placed:
        x,y,w,h=[t[k]//4 for k in ("x","y","w","h")]
        a=occupied[t["layer"],y:y+h,x:x+w]
        if a.any():raise ValueError("cross-chart block")
        a[:]=True
    return placed,len(shelves)
def reduce_owned(x,y,maps,bounds,level,w,h):
    x0,y0,X,Y=bounds;s=1<<level
    cols,rows=X-x0,Y-y0
    ix=x//s-x0;iy=y//s-y0
    idx=iy*cols+ix
    count=np.bincount(idx,minlength=cols*rows)
    if not len(idx) or np.any(idx<0) or np.any(idx>=cols*rows):raise ValueError("ownership")
    own=np.zeros((h,w),bool)
    own[GUARD:GUARD+rows,GUARD:GUARD+cols]=count.reshape(rows,cols)>0
    donor=distance_transform_edt(~own,return_distances=False,return_indices=True)
    result={}
    for c,values in maps.items():
        a=values.astype(np.float64)/255
        if c=="albedo":a[:,:3]=srgb_to_linear(a[:,:3])
        if c=="normal":
            a[:,:3]=a[:,:3]*2-1
            a[:,:3]/=np.linalg.norm(a[:,:3],axis=1,keepdims=True)
        v=np.stack([np.bincount(idx,weights=a[:,k],minlength=cols*rows)/np.maximum(count,1) for k in range(4)],axis=1)
        if c=="normal":
            active=count>0
            lengths=np.linalg.norm(v[active,:3],axis=1,keepdims=True)
            if np.any(lengths<1e-8):raise ValueError("normal cancellation")
            v[active,:3]=v[active,:3]/lengths*.5+.5
        if c=="albedo":v[:,:3]=linear_to_srgb(v[:,:3])
        v[:,3]=1
        tile=np.zeros((h,w,4),np.uint8)
        tile[GUARD:GUARD+rows,GUARD:GUARD+cols]=np.rint(np.clip(v.reshape(rows,cols,4),0,1)*255).astype(np.uint8)
        result[c]=tile[donor[0],donor[1]]
    return result,int(np.count_nonzero(count))
def run_pair(z,prefix,lod,dest):
    def read(n):return z.read(prefix+n)
    p=f"current-normal-transfer/transfer-0-{lod}/"
    rows=json.loads(read(p+"lit/self-a/frame-audit.json"))
    labels,charts,ic,bc=chart_raster(rows)
    if ic or bc:raise ValueError("overlapping charts")
    mapping=json.loads(read(f"agl033r3/lod{lod}/a/ids.json"))
    ids={(int(q["surface"]),tuple(q["faces"])):int(q["chart"]) for q in mapping}
    if len(ids)!=len(charts):raise ValueError("chart map count")
    maps={}
    for c in CHANNELS:
        f=p+"a/output/normal.png" if c=="normal" else f"current-detail-transfer/transfer-0-{lod}/a/output/{c}.png"
        maps[c]=np.asarray(Image.open(io.BytesIO(read(f))).convert("RGBA"))
        if not np.array_equal(maps[c][...,3]>127,labels>0):raise ValueError("coverage")
    by_id={ids[(c["surface"],tuple(c["faces"]))]:c for c in charts}
    tiles=[]
    for i,c in by_id.items():
        for level in LEVELS:
            if level>terminal(c["box"]):continue
            b=tile_bounds(c["box"],level)
            tiles.append(dict(id=i,level=level,bounds=b,w=aligned(b[2]-b[0]+2*GUARD),h=aligned(b[3]-b[1]+2*GUARD)))
    placed,n=pack(tiles)
    pages={c:np.zeros((n,PAGE,PAGE,2 if c=="nor" else 4),np.uint8) for c in ("col","orm","nor")}
    meta=np.zeros((len(LEVELS),len(charts)+1,4),np.float32)
    cache={};max_angle=0.;violations=0;cells=0
    for t in placed:
        i=t["id"];c=by_id[i];x0,y0,X,Y=c["box"]
        if i not in cache:
            y,x=np.nonzero(labels[y0:Y,x0:X]==c["chart"]);x+=x0;y+=y0
            cache[i]=(x,y,{k:a[y,x] for k,a in maps.items()})
        x,y,samples=cache[i]
        out,num=reduce_owned(x,y,samples,t["bounds"],t["level"],t["w"],t["h"]);cells+=num
        rg=pack_rg8(out["normal"]);e,b=rg8_error(out["normal"],rg);max_angle=max(max_angle,e);violations+=b
        ox,oy=t["x"],t["y"];r=np.s_[t["layer"],oy:oy+t["h"],ox:ox+t["w"]]
        for k,a in (("col",out["albedo"]),("orm",pack_orm(out["ao"],out["roughness"],out["metallic"])),("nor",rg)):pages[k][r]=a
        bx,by,_,_=t["bounds"]
        meta[t["level"]-3,i]=[ox+GUARD-bx,oy+GUARD-by,t["layer"],t["level"]]
    for i,c in by_id.items():
        for level in LEVELS:
            if level>terminal(c["box"]):meta[level-3,i]=meta[terminal(c["box"])-3,i]
    dest.mkdir(parents=True,exist_ok=False)
    files={}
    for k,arr in pages.items():
        for layer,a in enumerate(arr):
            name=f"{k}-{layer}.raw";raw=a.tobytes();(dest/name).write_bytes(raw);files[name]=hashlib.sha256(raw).hexdigest()
    raw=meta.tobytes();(dest/"lookup.raw").write_bytes(raw);files["lookup.raw"]=hashlib.sha256(raw).hexdigest()
    report=dict(charts=len(charts),source_texels=int((labels>0).sum()),tiles=len(placed),pages=n,page_size=PAGE,coarse_cells=cells,metadata_width=len(charts)+1,bytes=sum(a.nbytes for a in pages.values())+meta.nbytes,normal_max_deg=max_angle,normal_over_limit=violations,levels=list(LEVELS),terminal_counts={str(l):sum(terminal(c["box"])==l for c in charts) for l in LEVELS},files=files)
    (dest/"manifest.json").write_text(json.dumps(report,indent=2))
    return report
if __name__=="__main__":
    family=sys.argv[2];prefix=f"uv2-intelligent-projection-{family}/"
    with zipfile.ZipFile(sys.argv[1]) as z:
        for lod in (1,2):
            report=run_pair(z,prefix,lod,Path(sys.argv[3])/f"{family}-{lod}")
            print(json.dumps({k:v for k,v in report.items() if k!="files"}),flush=True)
