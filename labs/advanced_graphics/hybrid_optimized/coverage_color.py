"""Coverage-aware color mip bank for a diagnostic candidate, no other chart donors."""
import io,json,hashlib,sys,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
sys.path.insert(0,str(Path(__file__).resolve().parent/"baseline"))
from hybrid_compile import chart_raster
from isolated_tail import pack,tile_bounds,aligned
LEVELS=tuple(range(2,7))
GUARD=4
def halve(a):
    h,w=a.shape[:2]
    return ((a.astype(np.uint16).reshape(h//2,2,w//2,2,4).sum((1,3))+2)//4).astype(np.uint8)
def compile_color(z,prefix,lod,tail,out):
    p=f"current-normal-transfer/transfer-0-{lod}/"
    def rd(n):return z.read(prefix+n)
    rows=json.loads(rd(p+"lit/self-a/frame-audit.json"))
    mapping=json.loads(rd(f"agl033r3/lod{lod}/a/ids.json"))
    labels,charts,ic,bc=chart_raster(rows)
    if ic or bc:raise ValueError("chart overlap")
    colors=np.array(Image.open(io.BytesIO(rd(f"current-detail-transfer/transfer-0-{lod}/a/output/albedo.png"))).convert("RGBA"))
    if not np.array_equal(colors[...,3]>127,labels>0):raise ValueError("source coverage")
    ids={(int(q["surface"]),tuple(q["faces"])):int(q["chart"]) for q in mapping}
    by_id={ids[c["surface"],tuple(c["faces"])]:c for c in charts}
    tiles=[]
    for i,c in by_id.items():
        for level in LEVELS:
            x,y,X,Y=tile_bounds(c["box"],level)
            tiles.append(dict(id=i,level=level,bounds=[x,y,X,Y],w=aligned(X-x+2*GUARD),h=aligned(Y-y+2*GUARD)))
    page=512
    if max(max(t["w"],t["h"]) for t in tiles)>512:page=1024
    placed,n=pack(tiles,page)
    by_chart={}
    for t in placed:by_chart.setdefault(t["id"],[]).append(t)
    pages=np.zeros((n,page,page,4),np.uint8)
    old_m=json.loads((tail/"manifest.json").read_text())
    width=old_m["metadata_width"]
    lookup=np.zeros((len(LEVELS),width,4),np.float32)
    texels=0
    for i,c in by_id.items():
        x,y,X,Y=c["box"];ts=by_chart[i]
        # Only the nonzero support needs storage; extract larger packed tiles with zeros.
        x0=(x-2)//64*64;y0=(y-2)//64*64
        X0=(X+2+63)//64*64;Y0=(Y+2+63)//64*64
        yy,xx=np.nonzero(labels[y:Y,x:X]==c["chart"])
        if not len(xx):raise ValueError("empty chart")
        texels+=len(xx)
        # EDT only over bbox plus two-pixel halo, not across the large mip crop.
        own=np.zeros((Y-y+4,X-x+4),bool);own[yy+2,xx+2]=True
        dist,donor=distance_transform_edt(~own,return_indices=True)
        image=np.zeros((*own.shape,4),np.uint8)
        image[yy+2,xx+2]=colors[y+yy,x+xx]
        image=image[donor[0],donor[1]]
        image[dist>2]=0
        # Outside original atlas: repeat_disable replicates edge; zero those positions
        # here because this is a deliberately isolated coverage approximation.
        a=np.zeros((Y0-y0,X0-x0,4),np.uint8)
        ox=x-2-x0;oy=y-2-y0
        a[oy:oy+image.shape[0],ox:ox+image.shape[1]]=image
        for level in range(1,7):
            a=halve(a)
            if level not in LEVELS:continue
            t=next(q for q in ts if q["level"]==level)
            bx,by,_,_=t["bounds"]
            sx=bx-GUARD-(x0>>level);sy=by-GUARD-(y0>>level)
            w,h=t["w"],t["h"];px,py=t["x"],t["y"]
            v=np.zeros((h,w,4),np.uint8)
            lx=max(0,sx);ly=max(0,sy);hx=min(a.shape[1],sx+w);hy=min(a.shape[0],sy+h)
            if hx>lx and hy>ly:v[ly-sy:hy-sy,lx-sx:hx-sx]=a[ly:hy,lx:hx]
            pages[t["layer"],py:py+h,px:px+w]=v
            lookup[level-2,i]=[px+GUARD-bx,py+GUARD-by,t["layer"],level]
    if texels!=int((labels>0).sum()):raise ValueError("texel count")
    out.mkdir(exist_ok=False,parents=True)
    files={}
    for j,a in enumerate(pages):
        b=a.tobytes();n=f"coverage-{j}.raw";(out/n).write_bytes(b);files[n]=hashlib.sha256(b).hexdigest()
    b=lookup.tobytes();(out/"coverage_lookup.raw").write_bytes(b);files["coverage_lookup.raw"]=hashlib.sha256(b).hexdigest()
    m=dict(charts=len(charts),texels=texels,pages=len(pages),page_size=page,metadata_width=width,metadata_height=len(LEVELS),bytes=pages.nbytes+lookup.nbytes,files=files,scope="owned chart, 2px padding, zero outside, encoded byte box mips")
    (out/"manifest.json").write_text(json.dumps(m,indent=2));return m
if __name__=="__main__":
    f=sys.argv[2];l=int(sys.argv[3])
    with zipfile.ZipFile(sys.argv[1]) as z:
        r=compile_color(z,f"uv2-intelligent-projection-{f}/",l,Path(sys.argv[4]),Path(sys.argv[5]))
        print(json.dumps(r))
