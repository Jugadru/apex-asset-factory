"""REV13: independent qualification of the diagnostic-only minimal attribute operator.
Does not qualify mixed-grid lifetime, performance, or production. No asset publication.
"""
import json,sys,shutil
from pathlib import Path
import numpy as np
from recovery_driver import digest,image,decode,secure_run,strict_log

HERE=Path(__file__).resolve().parent
def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    prior=w/"agl033r9-separable";out=w/"agl033r13-minimal";out.mkdir()
    approved=json.loads((prior/"receipt.json").read_text())
    if len(approved)!=2 or any(q["status"]!="PASS" for q in approved):raise ValueError("separable gate")
    helper=HERE/"native/minimal_identity.gd";body=HERE/"native/minimal_identity_body.gd.txt"
    if digest(helper)!="0a84f8fbdc6152202cc308e0755a0be7eea2a64f473469c2aaa76b765973256d" or digest(body)!="d4fb3e111b29765ef557bca092dc23697c40b17fdc5ddb335fd3b2eba79d5522":raise ValueError("tested source identity")
    receipts=[]
    for lod in (1,2):
        loc=w/f"current-normal-transfer/transfer-0-{lod}";project=loc/"lit/project"
        asset=project/"asset.glb";sha=digest(asset)
        if sha!=json.loads((loc/"receipt.json").read_text())["normal_transfer"]["source_target_hashes"][1]:raise ValueError("GLB provenance")
        ref=prior/f"lod{lod}";pages=w/"agl033r2/pages"/f"{family}-{lod}"
        source=project/"separable_scene.gd"
        if digest(source)!="29df77205f1ef59d2c1b6c20a7d1ad654dd3e2df6bd7e0067e646c673f6ed55f":raise ValueError("pinned scene identity")
        s=source.read_text();s=s[:s.index("    for scale in [1,2,4]:")].replace("const Bank=",'const Identity=preload("res://minimal_identity.gd")\nconst Bank=')
        scene=project/"minimal_fixture_scene.gd";scene.write_text(s+body.read_text())
        if digest(scene)!="6e7caedd8c0e7f30266c537113967f14464f13f3748187cda892726990373c11":raise ValueError("generated fixture identity")
        shutil.copyfile(helper,project/helper.name)
        hashes={p.name:digest(p) for p in pages.iterdir() if p.is_file()}
        result=out/f"lod{lod}";result.mkdir()
        checks=[];payload=[]
        for trial in ("a","b"):
            cap=result/trial;cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://minimal_fixture_scene.gd","--",str(pages),str(loc/"lit/self-a/frame-audit.json"),str(cap),str(ref/"tail"),str(ref/"coverage")],project,project/f"agl033r13-minimal-{trial}.log",240))
            (cap/"run.log").write_text(log)
            rr=[json.loads(x.split(" ",1)[1]) for x in log.splitlines() if x.startswith("AGL033R13_PAYLOAD_FIXTURE ")]
            if len(rr)!=1 or not rr[0]["hierarchy_unchanged"] or not 0<rr[0]["minimal_bytes"]<rr[0]["source_bytes"]:raise ValueError("payload receipt")
            payload.append(rr[0])
            if (cap/"ids.json").read_bytes()!=(ref/"a/ids.json").read_bytes():raise ValueError("mapping drift")
            for scale in (1,2,4):
                for view in range(3):
                    k=f"s{scale}-v{view}";m=image(cap/(k+"-mask.png"));mask=m.max(2)>127
                    a=image(cap/(k+"-full.png"));b=image(cap/(k+"-minimal.png"))
                    exact=bool(np.array_equal(a,b))
                    coverage=bool(np.array_equal(b.max(2)>0,mask))
                    original=bool(np.array_equal(m,image(ref/"a"/(k+"-mask.png"))))
                    valid=bool(mask.any() and np.all(decode(b,mask)==23)) if coverage else False
                    checks.append(dict(trial=trial,scale=scale,view=view,exact=exact,coverage=coverage,original=original,valid=valid,pixels=int(mask.sum())))
        aa=[dict(name=p.name,exact=p.read_bytes()==(result/"b"/p.name).read_bytes()) for p in sorted((result/"a").glob("*.png"))]
        if len(aa)!=27 or len(checks)!=18:raise ValueError("capture accounting")
        if digest(asset)!=sha or hashes!={p.name:digest(p) for p in pages.iterdir() if p.is_file()}:raise ValueError("input mutation")
        for kind in ("tail","coverage"):
            for n,h in approved[lod-1][kind]["files"].items():
                if digest(ref/kind/n)!=h:raise ValueError("bank mutation")
        ok=all(all(q[x] for x in ("exact","coverage","original","valid")) for q in checks) and all(q["exact"] for q in aa)
        receipt=dict(lod=lod,checks=checks,aa=aa,payload=payload,status="PASS" if ok else "FAIL",promotion="BLOCKED",scope="single-model minimal diagnostic operator")
        (result/"receipt.json").write_text(json.dumps(receipt,indent=2));receipts.append(receipt)
    (out/"receipt.json").write_text(json.dumps(receipts,indent=2))
    if any(q["status"]!="PASS" for q in receipts):raise ValueError("minimal diagnostic qualification failed")
if __name__=="__main__":main()
