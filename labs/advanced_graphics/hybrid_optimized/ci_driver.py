"""Compile and qualify original full scenes in the native CI workspace."""
import hashlib,json,shutil,sys,zipfile
from pathlib import Path
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"hybrid_compiler"))
sys.path.insert(0,str(HERE.parents[2]/"tools"))
from compile_optimized import run as compile_pair
from asset_factory.secure_run import run as secure_run
from asset_factory.legacy_authored_chain import strict_log
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compare(a,b,mask):
    a,b=[np.asarray(Image.open(p).convert("RGB"),dtype=np.int16) for p in (a,b)]
    m=np.asarray(Image.open(mask).convert("RGB")).max(axis=2)>127
    if not m.any():raise ValueError("empty silhouette")
    d=np.abs(a-b)[m]
    return {"pixels":int(m.sum()),"mae":float(d.mean()),"p95":float(np.percentile(d.max(axis=1),95)),"max":int(d.max())}
def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    out=w/"agl032";out.mkdir()
    payload=out/"source.zip"
    with zipfile.ZipFile(payload,"w",compression=zipfile.ZIP_STORED) as z:
        for lod in (1,2):
            p=f"current-normal-transfer/transfer-0-{lod}/"
            for n in ("lit/self-a/frame-audit.json","a/output/receipt.json","a/output/normal.png"):
                z.write(w/(p+n),p+n)
            for c in ("albedo","roughness","metallic","ao"):
                n=f"current-detail-transfer/transfer-0-{lod}/a/output/{c}.png"
                z.write(w/n,n)
    compile_pair(payload,family,out/"pages")
    receipts=[]
    for lod in (1,2):
        loc=w/f"current-normal-transfer/transfer-0-{lod}"
        base=json.loads((loc/"receipt.json").read_text())
        if base["status"]!="PASS":raise ValueError("previous gate not qualified")
        project=loc/"lit/project";asset=project/"asset.glb"
        sha=digest(asset)
        if sha!=base["normal_transfer"]["source_target_hashes"][1]:raise ValueError("GLB provenance")
        for n in ("scene_adapter.gd","optimized.gdshader","full_scene_probe.gd"):
            shutil.copyfile(HERE/"native"/n,project/n)
        result=out/f"lod{lod}";result.mkdir()
        for trial in ("a","b"):
            cap=result/trial;cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://full_scene_probe.gd","--",str(out/"pages"/f"{family}-{lod}"),str(loc/"lit/self-a/frame-audit.json"),str(cap)],project,project/f"agl032-{trial}.log",240))
            (cap/"run.log").write_text(log)
            if "AGL032_FULL_SCENE " not in log:raise ValueError("missing full scene receipt")
        metrics=[]
        for scale in (1,2,4):
            for v in range(3):
                prefix=f"s{scale}-v{v}"
                for mode in ("mask","lit"):
                    f=prefix+"-"+mode+".png"
                    if (result/"a"/f).read_bytes()!=(result/"b"/f).read_bytes():raise ValueError("full scene A/A drift")
                mask=result/"a"/(prefix+"-mask.png")
                for route in ("self","cross"):
                    prior=w/f"agl003/lod{lod}/{route}-{scale}/v{v}-mask.png"
                    if not np.array_equal(np.asarray(Image.open(mask)),np.asarray(Image.open(prior))):raise ValueError("full scene silhouette drift")
                    a=prior.with_name(f"v{v}-lit.png");b=result/"a"/(prefix+"-lit.png")
                    q=compare(a,b,mask);q.update(route=route,scale=scale,view=v)
                    q["status"]="PASS" if q["mae"]<=8 and q["p95"]<=32 else "FAIL"
                    metrics.append(q)
        if digest(asset)!=sha:raise ValueError("GLB mutated")
        receipt={"lod":lod,"metrics":metrics,"status":"PASS" if all(q["status"]=="PASS" for q in metrics) else "FAIL","promotion":"BLOCKED"}
        (result/"receipt.json").write_text(json.dumps(receipt,indent=2));receipts.append(receipt)
    (out/"receipt.json").write_text(json.dumps(receipts,indent=2))
    if any(r["status"]!="PASS" for r in receipts):raise ValueError("full scene PBR diagnostic failed")
if __name__=="__main__":main()
