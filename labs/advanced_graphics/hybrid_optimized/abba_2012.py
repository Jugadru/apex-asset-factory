"""Full original 2012 LOD1: balanced ABBA/BAAB timing, no promotion."""
import json,sys,statistics
from pathlib import Path
import numpy as np
from recovery_driver import digest,image,secure_run,strict_log
from grouped_recovery_driver import grids

def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    if family!="2012":return
    prior=w/"agl033r3";split=w/"agl033r2"
    if any(r["status"]!="PASS" for r in json.loads((prior/"receipt.json").read_text())):raise ValueError("grouped prerequisite")
    loc=w/"current-normal-transfer/transfer-0-1";project=loc/"lit/project"
    asset=project/"asset.glb";base=json.loads((loc/"receipt.json").read_text());sha=digest(asset)
    if base["status"]!="PASS" or sha!=base["normal_transfer"]["source_target_hashes"][1]:raise ValueError("GLB provenance")
    atlas=loc/"a/output/padded";pages=split/"pages/2012-1";audit=loc/"lit/self-a/frame-audit.json"
    inputs=[asset,audit,*sorted(atlas.glob("*.png")),*sorted(pages.iterdir())]
    inputs=[p for p in inputs if p.is_file()];hashes={str(p):digest(p) for p in inputs}
    out=w/"agl033r5-abba";out.mkdir()
    rows=[]
    for block,order in enumerate(("ABBA","BAAB")):
        for slot,arch in enumerate(order):
            mode="split" if arch=="A" else "grouped"
            marker="AGL033R2" if arch=="A" else "AGL033R3"
            script="recovery_full_scene.gd" if arch=="A" else "recovery_grouped_scene.gd"
            ref=(split if arch=="A" else prior)/"lod1/a"
            cap=out/f"{block}-{slot}-{arch}";cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://"+script,"--",str(pages),str(audit),str(cap),str(atlas)],project,project/f"abba-{block}-{slot}.log",240))
            (cap/"run.log").write_text(log)
            if marker+"_FULL_SCENE " not in log:raise ValueError("missing scene receipt")
            if (cap/"ids.json").read_bytes()!=(ref/"ids.json").read_bytes():raise ValueError("mapping changed")
            for f in sorted(ref.glob("*.png")):
                if not np.array_equal(image(cap/f.name),image(f)):raise ValueError("capture drift "+f.name)
            actual=grids(cap/"run.log",marker+"_GRID");expected=grids(ref/"run.log",marker+"_GRID")
            for k,r in sorted(actual.items()):
                if any(r[n]!=expected[k][n] for n in ("triangles_nominal","surfaces_per_car","draw_calls_median","primitives_median")):raise ValueError("workload drift")
                rows.append(dict(block=block,slot=slot,architecture=mode,**r))
            (out/"progress.json").write_text(json.dumps(rows,indent=2))
    if any(digest(Path(p))!=h for p,h in hashes.items()):raise ValueError("input mutation")
    summary=[]
    for amount in (1,5,10,20,40):
        for mode in ("static","wheel_local_probe"):
            sub=[r for r in rows if r["instances"]==amount and r["mode"]==mode]
            a=[r["median_ms"] for r in sub if r["architecture"]=="split"];b=[r["median_ms"] for r in sub if r["architecture"]=="grouped"]
            if len(a)!=4 or len(b)!=4:raise ValueError("incomplete ABBA")
            summary.append(dict(instances=amount,mode=mode,split=a,grouped=b,split_median=statistics.median(a),grouped_median=statistics.median(b),ratio=statistics.median(b)/statistics.median(a)))
    receipt=dict(status="PASS",order=["ABBA","BAAB"],rows=rows,summary=summary,asset_sha256=sha,scope="same-runner separate process trials; wall frame cadence, no physics; performance diagnostic not promotion",promotion="BLOCKED")
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2))
if __name__=="__main__":main()
