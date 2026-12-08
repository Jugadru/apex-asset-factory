"""REV9: qualify exact REV8 separable isolated filtering; unchanged visual gates."""
import json,sys,shutil
from pathlib import Path
import numpy as np
from directional_tail import run_pair
from separable_recovery import prepare_native
from coverage_color import compile_color
from separable_support import certify
from recovery_driver import digest,image,compare,identify,secure_run,strict_log
from grouped_recovery_driver import grids
class Workspace:
    def __init__(self,path):self.path=path
    def read(self,name):return (self.path/name).read_bytes()
def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    here=Path(__file__).resolve().parent
    prior=w/"agl033r3";split=w/"agl033r2";out=w/"agl033r9-separable";out.mkdir()
    qualified=json.loads((prior/"receipt.json").read_text())
    if len(qualified)!=2 or any(r["status"]!="PASS" for r in qualified):raise ValueError("grouped recovery must pass first")
    receipts=[]
    for lod in (1,2):
        loc=w/f"current-normal-transfer/transfer-0-{lod}";project=loc/"lit/project";asset=project/"asset.glb"
        base=json.loads((loc/"receipt.json").read_text());sha=digest(asset)
        if base["status"]!="PASS" or sha!=base["normal_transfer"]["source_target_hashes"][1]:raise ValueError("GLB provenance")
        result=out/f"lod{lod}";result.mkdir()
        tail=result/"tail";report=run_pair(Workspace(w),"",lod,tail)
        if report["normal_over_limit"]:raise ValueError("tail RG8 angular gate")
        pages=split/"pages"/f"{family}-{lod}"
        coverage=result/"coverage";cov=compile_color(Workspace(w),"",lod,tail,coverage)
        support=certify(w,lod,tail,coverage,pages)
        hashes={f.name:digest(f) for f in pages.iterdir() if f.is_file()}
        prepare_native(here/"native",project)
        shutil.copyfile(here/"native/recovery_grouped_adapter.gd",project/"recovery_grouped_adapter.gd")
        ref=prior/f"lod{lod}";checks=[];grid=[];metrics=[];attribution=[];vs_grouped=[]
        for trial in ("a","b"):
            cap=result/trial;cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://separable_scene.gd","--",str(pages),str(loc/"lit/self-a/frame-audit.json"),str(cap),str(tail),str(coverage)],project,project/f"agl033r9-separable-{trial}.log",240))
            (cap/"run.log").write_text(log)
            if "AGL033R8_FULL_SCENE " not in log or "AGL033R4_TAIL_BANK " not in log:raise ValueError("missing native receipt")
            checks.append({"kind":"mapping","trial":trial,"equal":(cap/"ids.json").read_bytes()==(ref/trial/"ids.json").read_bytes()})
            a,b=grids(ref/trial/"run.log","AGL033R3_GRID"),grids(cap/"run.log","AGL033R8_GRID")
            for k in sorted(a):
                x,y=a[k],b[k]
                ok=all(x[n]==y[n] for n in ("triangles_nominal","surfaces_per_car","draw_calls_median","primitives_median"))
                grid.append(dict(trial=trial,instances=k[0],mode=k[1],qualified=x,tail=y,status="PASS" if ok else "FAIL"))
        mapping=json.loads((result/"a"/"ids.json").read_text())
        for scale in (1,2,4):
            for v in range(3):
                name=f"s{scale}-v{v}"
                for mode in ("mask","lit","pure","chart","triangle","weight"):
                    f=name+"-"+mode+".png";a=result/"a"/f;b=result/"b"/f
                    checks.append(dict(kind="A/A",capture=f,equal=a.read_bytes()==b.read_bytes()))
                    if mode in ("mask","pure","chart","triangle"):
                        checks.append(dict(kind="qualified control",capture=f,equal=bool(np.array_equal(image(a),image(ref/"a"/f)))))
                mask=image(result/"a"/(name+"-mask.png")).max(2)>127
                candidate=image(result/"a"/(name+"-lit.png"))
                q=compare(image(ref/"a"/(name+"-lit.png")),candidate,mask);q.update(scale=scale,view=v);vs_grouped.append(q)
                for route in ("self","cross"):
                    p=w/f"agl003/lod{lod}/{route}-{scale}/v{v}-mask.png"
                    checks.append(dict(kind="original silhouette",route=route,capture=name,equal=bool(np.array_equal(image(p),image(result/"a"/(name+"-mask.png"))))))
                    original=image(p.with_name(f"v{v}-lit.png"))
                    q=compare(original,candidate,mask);q.update(route=route,scale=scale,view=v,status="PASS" if q["mae"]<=8 and q["p95"]<=32 else "FAIL");metrics.append(q)
                    if route=="cross":
                        q=identify(result/"a",name,mask,mapping,original,candidate);q.update(scale=scale,view=v);attribution.append(q)
        if digest(asset)!=sha or hashes!={f.name:digest(f) for f in pages.iterdir() if f.is_file()} or any(digest(tail/n)!=h for n,h in report["files"].items()) or any(digest(coverage/n)!=h for n,h in cov["files"].items()):raise ValueError("input mutation")
        ok=all(q["equal"] for q in checks) and all(q["status"]=="PASS" for q in grid+metrics)
        receipt=dict(lod=lod,checks=checks,grid=grid,metrics=metrics,attribution=attribution,vs_grouped=vs_grouped,tail=report,coverage=cov,support=support,status="PASS" if ok else "FAIL",promotion="BLOCKED")
        (result/"receipt.json").write_text(json.dumps(receipt,indent=2));receipts.append(receipt)
    (out/"receipt.json").write_text(json.dumps(receipts,indent=2))
    if any(r["status"]!="PASS" for r in receipts):raise ValueError("separable isolated qualification failed")
if __name__=="__main__":main()
