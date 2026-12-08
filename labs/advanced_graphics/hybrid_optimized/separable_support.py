"""Verify actual bilinear support for each chart, using the exact chart-clamped domain."""
import json,hashlib
import numpy as np
from hybrid_compile import chart_raster
from isolated_tail import pack,tile_bounds,aligned,terminal
from optimized import layout
def certify(w,lod,tail,coverage,pages):
    rows=json.loads((w/f"current-normal-transfer/transfer-0-{lod}/lit/self-a/frame-audit.json").read_text())
    mapping=json.loads((w/f"agl033r3/lod{lod}/a/ids.json").read_text())
    labels,charts,ic,bc=chart_raster(rows)
    if ic or bc:raise ValueError("chart overlap")
    ids={(int(q["surface"]),tuple(q["faces"])):int(q["chart"]) for q in mapping}
    byid={ids[c["surface"],tuple(c["faces"])]:c for c in charts}
    cm=json.loads((coverage/"manifest.json").read_text());tm=json.loads((tail/"manifest.json").read_text())
    for bank,m in ((coverage,cm),(tail,tm)):
        for name,h in m["files"].items():
            if hashlib.sha256((bank/name).read_bytes()).hexdigest()!=h:raise ValueError("bank hash")
    cv=np.fromfile(coverage/"coverage_lookup.raw",np.float32).reshape(5,len(charts)+1,4)
    meta=np.fromfile(tail/"lookup.raw",np.float32).reshape(5,len(charts)+1,4)
    def support(lo,hi,origin,extent):
        L=np.floor(lo-.5-1e-3);H=np.floor(hi-.5+1e-3)+1
        margin=min((L-origin).min(),(origin+extent-1-H).min())
        if margin<3:raise ValueError("bilinear guard")
        return float(margin)
    def tiles(levels):
        result=[]
        for i,c in byid.items():
            for lev in levels(c):
                x,y,X,Y=tile_bounds(c["box"],lev)
                result.append(dict(id=i,level=lev,bounds=[x,y,X,Y],w=aligned(X-x+8),h=aligned(Y-y+8)))
        return result
    def verify_tile(t,q,lev):
        bx,by,_,_=t["bounds"];i=t["id"]
        if not np.array_equal(q,np.array([t["x"]+4-bx,t["y"]+4-by,t["layer"],lev],np.float32)):raise ValueError("lookup drift")
        lo=meta[4,i,:2].astype(float)*2048/(1<<lev)+q[:2];hi=meta[4,i,2:].astype(float)*2048/(1<<lev)+q[:2]
        return support(lo,hi,np.array([t["x"],t["y"]]),np.array([t["w"],t["h"]]))
    placed,n=pack(tiles(lambda c:range(2,7)),cm["page_size"])
    if n!=cm["pages"]:raise ValueError("coverage page count")
    mc=min(verify_tile(t,cv[t["level"]-2,t["id"]],t["level"]) for t in placed)
    placed2,n=pack(tiles(lambda c:range(3,terminal(c["box"])+1)))
    if n!=tm["pages"]:raise ValueError("tail page count")
    tt={(t["id"],t["level"]):t for t in placed2}
    mt=min(verify_tile(tt[i,int(meta[lev-3,i,3])],meta[lev-3,i],int(meta[lev-3,i,3])) for i in byid for lev in range(3,7))
    base,_=layout(charts);mb=999
    remap={(int(t["surface"]),tuple(t["faces"])):t for t in json.loads((pages/"manifest.json").read_text())["uv_remap"]}
    for t in base:
        i=ids[t["surface"],tuple(t["faces"])];x,y,bw,bh=t["rect"];x0,y0,X,Y=t["box"];g=t["guard"]
        bias=np.array([x+g-x0,y+g-y0])
        r=remap[t["surface"],tuple(t["faces"])]
        if r["shape"]!=t["shape"] or r["layer"]!=t["layer"]:raise ValueError("base layout drift")
        row=rows[t["surface"]]
        uv=np.asarray(row["uv"]).reshape(-1,2)[np.asarray(row["ids"],dtype=int).reshape(-1,3)[t["faces"]]]
        if not np.allclose(np.asarray(r["uv"])*np.array(t["shape"])-bias,uv*2048,atol=1e-7,rtol=0):raise ValueError("base remap")
        for lev in range(3):
            s=1<<lev;lo=(meta[4,i,:2].astype(float)*2048+bias)/s;hi=(meta[4,i,2:].astype(float)*2048+bias)/s
            mb=min(mb,support(lo,hi,np.array([x,y])/s,np.array([bw,bh])/s))
    return dict(charts=len(charts),base_checks=3*len(charts),tail_checks=4*len(charts),coverage_checks=len(placed),min_base_margin=mb,min_tail_margin=mt,min_coverage_margin=mc)
