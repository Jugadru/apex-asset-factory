import sys, json, time, hashlib, zipfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/"baseline"))
from hybrid_compile import chart_raster,load_pair,compile_group
from optimized import layout,pack_orm,pack_rg8,rg8_error
def run(file,family,dest):
    with zipfile.ZipFile(file) as z:
        for lod in (1,2):
            start=time.monotonic()
            rows,r,maps=load_pair(z,lod);labels,charts,conf,boundary=chart_raster(rows)
            mask=maps["normal"][...,3]>127
            if conf or boundary or not np.array_equal(mask,labels>0) or len(charts)!=r["chart_count"]:raise ValueError("coverage")
            for c,a in maps.items():
                if not np.array_equal(a[...,3]>127,mask):raise ValueError("channel coverage")
            tiles,groups=layout(charts)
            pair=dest/f"{family}-{lod}";pair.mkdir(parents=True,exist_ok=False)
            report={"family":family,"lod":lod,"charts":len(charts),"texels":0,"pages":0,"rgba_bytes":0,"compact_bytes":0,"bc7_candidate_bytes":0,"normal_max_deg":0.,"normal_over_limit":0,"groups":[],"uv_remap":[]}
            for shape,layers in sorted(groups.items()):
                for i,ts in enumerate(layers):
                    lev,n=compile_group(shape,ts,labels,maps,2)
                    report["texels"]+=n;report["pages"]+=1
                    for t in ts:
                        x,y,w,h=t["rect"];x0,y0,x1,y1=t["box"];g=t["guard"]
                        row=rows[t["surface"]];uv=np.asarray(row["uv"]).reshape(-1,2);ids=np.asarray(row["ids"]).reshape(-1,3)[t["faces"]]
                        old=uv[ids];bias=np.array([x+g-x0,y+g-y0]);new=(old*2048+bias)/np.array(shape)
                        if not np.allclose((new*np.array(shape)-bias)/2048,old,atol=1e-13,rtol=0):raise ValueError("UV remap")
                        report["uv_remap"].append({"surface":t["surface"],"faces":t["faces"],"shape":list(shape),"layer":i,"uv":new.tolist()})
                    prefix=f"{shape[0]}x{shape[1]}-{i}"
                    for m in range(3):
                        a=lev["albedo"][m];orm=pack_orm(lev["ao"][m],lev["roughness"][m],lev["metallic"][m]);rg=pack_rg8(lev["normal"][m])
                        e,b=rg8_error(lev["normal"][m],rg);report["normal_max_deg"]=max(report["normal_max_deg"],e);report["normal_over_limit"]+=b
                        for c,q in zip(("col","orm","nor"),(a,orm,rg)):
                            p=pair/f"{prefix}-{c}-{m}.raw";p.write_bytes(q.tobytes())
                        report["rgba_bytes"]+=a.shape[0]*a.shape[1]*20
                        report["compact_bytes"]+=a.nbytes+orm.nbytes+rg.nbytes
                        report["bc7_candidate_bytes"]+=a.shape[0]*a.shape[1]+orm.nbytes+rg.nbytes
                    report["groups"].append({"shape":list(shape),"layer":i,"prefix":prefix})
            if report["texels"]!=int(mask.sum()):raise ValueError("texel count")
            report["triangles"]=sum(len(t["faces"]) for t in tiles);report["seconds"]=time.monotonic()-start
            (pair/"manifest.json").write_text(json.dumps(report,separators=(",",":")))
            print(json.dumps({k:v for k,v in report.items() if k not in ("groups","uv_remap")}),flush=True)
if __name__=="__main__":run(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
