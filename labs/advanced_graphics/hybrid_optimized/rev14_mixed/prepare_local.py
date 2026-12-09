import sys,io,json,zipfile,hashlib,shutil
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"baseline"))
from hybrid_compile import chart_raster,compile_group
from optimized import layout,pack_orm,pack_rg8,rg8_error
from directional_tail import run_pair
def prepare(archive,family,lod,out):
    with zipfile.ZipFile(archive) as z:
        prefix=f"uv2-intelligent-projection-{family}/"
        def read(p):return z.read(prefix+p)
        loc=f"current-normal-transfer/transfer-0-{lod}/"
        rows=json.loads(read(loc+"lit/self-a/frame-audit.json"))
        m=json.loads(read(f"agl033r2/pages/{family}-{lod}/manifest.json"))
        labels,charts,ic,bc=chart_raster(rows);assert ic==bc==0
        maps={}
        for c in ("albedo","ao","roughness","metallic","normal"):
            f=loc+"a/output/normal.png" if c=="normal" else f"current-detail-transfer/transfer-0-{lod}/a/output/{c}.png"
            maps[c]=np.array(Image.open(io.BytesIO(read(f))).convert("RGBA"))
            assert np.array_equal(maps[c][...,3]>127,labels>0)
        tiles,groups=layout(charts)
        mtiles={(t["surface"],tuple(t["faces"])):t for t in m["uv_remap"]}
        pages=out/"pages";pages.mkdir(parents=True)
        for shape,layers in sorted(groups.items()):
            for i,ts in enumerate(layers):
                lev,n=compile_group(shape,ts,labels,maps,2)
                for t in ts:
                    q=mtiles[t["surface"],tuple(t["faces"])]
                    assert q["shape"]==list(shape) and q["layer"]==i
                    x,y,w,h=t["rect"];x0,y0,X,Y=t["box"];g=t["guard"]
                    row=rows[t["surface"]];uv=np.asarray(row["uv"]).reshape(-1,2)[np.asarray(row["ids"],dtype=int).reshape(-1,3)[t["faces"]]]
                    assert np.allclose((uv*2048+np.array([x+g-x0,y+g-y0]))/np.array(shape),q["uv"],atol=1e-12,rtol=0)
                for j in range(3):
                    a=lev["albedo"][j];orm=pack_orm(lev["ao"][j],lev["roughness"][j],lev["metallic"][j]);rg=pack_rg8(lev["normal"][j])
                    assert rg8_error(lev["normal"][j],rg)[1]==0
                    for c,v in zip(("col","orm","nor"),(a,orm,rg)):
                        (pages/f"{shape[0]}x{shape[1]}-{i}-{c}-{j}.raw").write_bytes(v.tobytes())
        (pages/"manifest.json").write_text(json.dumps(m))
        project=out/"project";project.mkdir()
        for n in ("asset.glb","asset.glb.import","project.godot"):
            (project/n).write_bytes(read(loc+"lit/project/"+n))
        receipt=json.loads(read(loc+"receipt.json"))
        assert hashlib.file_digest((project/"asset.glb").open("rb"),"sha256").hexdigest()==receipt["normal_transfer"]["source_target_hashes"][1]
        (out/"rows.json").write_text(json.dumps(rows))
        atlas=out/"atlas";atlas.mkdir()
        for c in maps:(atlas/(c+".png")).write_bytes(read(loc+"a/output/padded/"+c+".png"))
        for n in (HERE/"native").iterdir():
            if n.suffix in (".gd",".gdshader"):shutil.copyfile(n,project/n.name)
        r=run_pair(z,prefix,lod,out/"tail")
        prior=json.loads(read(f"agl033r5/lod{lod}/receipt.json"))["tail"]
        assert r["files"]==prior["files"]
        print(family,lod,"prepared",m["triangles"],"triangles",r["bytes"],"tail bytes",flush=True)
if __name__=="__main__":prepare(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]))
