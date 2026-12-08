"""AGL-003.3 REV2: full original GLB recovery. Retain pure candidate and explicit fallback evidence."""
import json, hashlib, shutil, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"hybrid_compiler"))
sys.path.insert(0,str(HERE.parents[2]/"tools"))
from compile_optimized import run as compile_pair
from asset_factory.secure_run import run as secure_run
from asset_factory.legacy_authored_chain import strict_log
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def image(p):return np.array(Image.open(p).convert("RGB"))
def compare(a,b,mask):
    d=np.abs(a.astype(np.int16)-b.astype(np.int16))[mask]
    if not len(d):raise ValueError("empty silhouette")
    return {"pixels":int(mask.sum()),"mae":float(d.mean()),"p95":float(np.percentile(d.max(axis=1),95)),"max":int(d.max())}
def decode(rgb,mask):
    if not np.array_equal(rgb.max(axis=2)>0,mask):raise ValueError("ID coverage")
    q=rgb[mask].astype(np.int32);digits=np.rint((q-48)/6).astype(np.int32)
    if np.any(digits<0) or np.any(digits>31) or np.any(np.abs(q-(48+6*digits))>2):raise ValueError("invalid calibrated ID code")
    return digits@np.array([1,32,1024],np.int32)
def identify(cap,prefix,mask,mapping,reference,candidate):
    chart=decode(image(cap/(prefix+"-chart.png")),mask)
    tri=decode(image(cap/(prefix+"-triangle.png")),mask)
    chart_lookup={int(r["chart"]):r for r in mapping}
    tri_lookup={}
    for r in mapping:
        for f in r["faces"]:
            k=int(r["face_offset"])+int(f)+1
            if k in tri_lookup:raise ValueError("duplicate triangle ID")
            tri_lookup[k]=int(r["chart"])
    pairs=np.unique(np.stack((chart,tri),axis=1),axis=0)
    if any(int(c) not in chart_lookup or tri_lookup.get(int(t))!=int(c) for c,t in pairs):raise ValueError("ID provenance")
    err=np.abs(reference.astype(np.int16)-candidate.astype(np.int16)).max(axis=2)[mask]>32
    groups={}
    for c,count in zip(*np.unique(chart[err],return_counts=True)):
        row=chart_lookup[int(c)];key=row["path"]
        groups[key]=groups.get(key,0)+int(count)
    return {"pixels":int(mask.sum()),"above32":int(err.sum()),"components":dict(sorted(groups.items(),key=lambda q:-q[1])),"charts":{str(int(c)):int(n) for c,n in zip(*np.unique(chart[err],return_counts=True))},"triangles":{str(int(c)):int(n) for c,n in zip(*np.unique(tri[err],return_counts=True))},"fallback_weight_nonzero_rgb":int((image(cap/(prefix+"-weight.png"))[mask].max(axis=1)>0).sum()),"fallback_weight_white_rgb":int((image(cap/(prefix+"-weight.png"))[mask].min(axis=1)==255).sum())}
def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    out=w/"agl033r2";out.mkdir()
    payload=out/"source.zip"
    with zipfile.ZipFile(payload,"w",compression=zipfile.ZIP_STORED) as z:
        for lod in (1,2):
            p=f"current-normal-transfer/transfer-0-{lod}/"
            for n in ("lit/self-a/frame-audit.json","a/output/receipt.json","a/output/normal.png"):z.write(w/(p+n),p+n)
            for c in ("albedo","roughness","metallic","ao"):
                n=f"current-detail-transfer/transfer-0-{lod}/a/output/{c}.png";z.write(w/n,n)
    compile_pair(payload,family,out/"pages")
    receipts=[]
    for lod in (1,2):
        loc=w/f"current-normal-transfer/transfer-0-{lod}";base=json.loads((loc/"receipt.json").read_text())
        if base["status"]!="PASS":raise ValueError("previous gate not qualified")
        project=loc/"lit/project";asset=project/"asset.glb";sha=digest(asset)
        if sha!=base["normal_transfer"]["source_target_hashes"][1]:raise ValueError("GLB provenance")
        atlas=loc/"a/output/padded"
        hashes={c:digest(atlas/(c+".png")) for c in ("albedo","roughness","metallic","ao","normal")}
        for c,h in hashes.items():
            if h!=base["normal_transfer"]["padding"]["channels"][c]["sha256"]:raise ValueError("atlas provenance")
        for n in ("recovery_adapter.gd","recovery.gdshader","diagnostic.gdshader","recovery_full_scene.gd"):shutil.copyfile(HERE/"native"/n,project/n)
        result=out/f"lod{lod}";result.mkdir()
        for trial in ("a","b"):
            cap=result/trial;cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://recovery_full_scene.gd","--",str(out/"pages"/f"{family}-{lod}"),str(loc/"lit/self-a/frame-audit.json"),str(cap),str(atlas)],project,project/f"agl033r2-{trial}.log",240))
            (cap/"run.log").write_text(log)
            if "AGL033R2_FULL_SCENE " not in log:raise ValueError("missing full scene receipt")
        if (result/"a"/"ids.json").read_bytes()!=(result/"b"/"ids.json").read_bytes():raise ValueError("ID map drift")
        mapping=json.loads((result/"a"/"ids.json").read_text());metrics=[];attribution=[]
        for scale in (1,2,4):
            for v in range(3):
                prefix=f"s{scale}-v{v}"
                for mode in ("mask","lit","pure","chart","triangle","weight"):
                    f=prefix+"-"+mode+".png"
                    if (result/"a"/f).read_bytes()!=(result/"b"/f).read_bytes():raise ValueError("A/A drift "+f)
                mask_rgb=image(result/"a"/(prefix+"-mask.png"));mask=mask_rgb.max(axis=2)>127
                recovered=image(result/"a"/(prefix+"-lit.png"));pure=image(result/"a"/(prefix+"-pure.png"))
                for route in ("self","cross"):
                    prior=w/f"agl003/lod{lod}/{route}-{scale}/v{v}-mask.png"
                    if not np.array_equal(mask_rgb,image(prior)):raise ValueError("silhouette drift")
                    ref=image(prior.with_name(f"v{v}-lit.png"))
                    for architecture,candidate in (("recovered",recovered),("pure",pure)):
                        q=compare(ref,candidate,mask);q.update(architecture=architecture,route=route,scale=scale,view=v)
                        q["status"]="PASS" if q["mae"]<=8 and q["p95"]<=32 else "FAIL";metrics.append(q)
                    if route=="cross":
                        h=identify(result/"a",prefix,mask,mapping,ref,recovered);h.update(scale=scale,view=v,architecture="recovered");attribution.append(h)
                        h=identify(result/"a",prefix,mask,mapping,ref,pure);h.update(scale=scale,view=v,architecture="pure");attribution.append(h)
        if digest(asset)!=sha or any(digest(atlas/(c+".png"))!=h for c,h in hashes.items()):raise ValueError("input mutation")
        receipt={"lod":lod,"metrics":metrics,"attribution":attribution,"pure_status":"PASS" if all(q["status"]=="PASS" for q in metrics if q["architecture"]=="pure") else "FAIL","status":"PASS" if all(q["status"]=="PASS" for q in metrics if q["architecture"]=="recovered") else "FAIL","scope":"explicit footprint fallback, not all-isolated mip qualification","promotion":"BLOCKED"}
        (result/"receipt.json").write_text(json.dumps(receipt,indent=2));receipts.append(receipt)
    (out/"receipt.json").write_text(json.dumps(receipts,indent=2))
    if any(r["status"]!="PASS" for r in receipts):raise ValueError("full scene PBR recovery diagnostic failed")
if __name__=="__main__":main()
