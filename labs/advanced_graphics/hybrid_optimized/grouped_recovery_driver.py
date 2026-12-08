"""REV3: compare grouped renderer with qualified recovery on the same native workspace."""
import json,sys,shutil
from pathlib import Path
import numpy as np
from recovery_driver import digest,image,compare,identify,secure_run,strict_log

MODES=("mask","lit","pure","chart","triangle","weight")
def grids(path,marker):
    rows={}
    for line in path.read_text().splitlines():
        if line.startswith(marker+" "):
            r=json.loads(line.split(" ",1)[1]);key=(int(r["instances"]),r["mode"])
            if key in rows:raise ValueError("duplicate grid receipt")
            rows[key]=r
    expected={(n,m) for n in (1,5,10,20,40) for m in ("static","wheel_local_probe")}
    if set(rows)!=expected:raise ValueError("missing grid receipt")
    for r in rows.values():
        if r.get("status")=="NOT_RUN" or not r["shared_mesh_rid"] or r["wheel_nodes"]!=4 or r["primitives_median"]!=r["triangles_nominal"]:raise ValueError("grid visibility or mesh-sharing gate")
    return rows

def main():
    w=Path(sys.argv[1]).resolve();godot=Path(sys.argv[2]).resolve();family=sys.argv[3]
    here=Path(__file__).resolve().parent
    split=w/"agl033r2";out=w/"agl033r3";out.mkdir()
    prior=json.loads((split/"receipt.json").read_text())
    if len(prior)!=2 or any(r["status"]!="PASS" for r in prior):raise ValueError("split recovery must qualify first")
    receipts=[]
    for lod in (1,2):
        loc=w/f"current-normal-transfer/transfer-0-{lod}"
        project=loc/"lit/project";asset=project/"asset.glb"
        base=json.loads((loc/"receipt.json").read_text());sha=digest(asset)
        if base["status"]!="PASS" or sha!=base["normal_transfer"]["source_target_hashes"][1]:raise ValueError("source provenance")
        atlas=loc/"a/output/padded";channels=("albedo","roughness","metallic","ao","normal")
        hashes={c:digest(atlas/(c+".png")) for c in channels}
        if any(h!=base["normal_transfer"]["padding"]["channels"][c]["sha256"] for c,h in hashes.items()):raise ValueError("atlas provenance")
        pages=split/"pages"/f"{family}-{lod}"
        page_hashes={str(f.relative_to(pages)):digest(f) for f in pages.iterdir() if f.is_file()}
        for n in ("recovery_grouped_adapter.gd","recovery_grouped.gdshader","recovery_grouped_scene.gd","diagnostic.gdshader"):
            shutil.copyfile(here/"native"/n,project/n)
        result=out/f"lod{lod}";result.mkdir()
        reference=split/f"lod{lod}";grid=[];checks=[]
        for trial in ("a","b"):
            cap=result/trial;cap.mkdir()
            log=strict_log(secure_run(["xvfb-run","-a",str(godot),"--path",str(project),"--rendering-method","gl_compatibility","--audio-driver","Dummy","--script","res://recovery_grouped_scene.gd","--",str(pages),str(loc/"lit/self-a/frame-audit.json"),str(cap),str(atlas)],project,project/f"agl033r3-{trial}.log",240))
            (cap/"run.log").write_text(log)
            if "AGL033R3_FULL_SCENE " not in log:raise ValueError("missing grouped scene receipt")
            old=grids(reference/trial/"run.log","AGL033R2_GRID");new=grids(cap/"run.log","AGL033R3_GRID")
            for key in sorted(old):
                a,b=old[key],new[key]
                ok=(a["triangles_nominal"]==b["triangles_nominal"] and b["draw_calls_median"]<=a["draw_calls_median"] and b["surfaces_per_car"]<a["surfaces_per_car"])
                grid.append({"trial":trial,"instances":key[0],"mode":key[1],"split":a,"grouped":b,"status":"PASS" if ok else "FAIL"})
            checks.append({"kind":"mapping","trial":trial,"equal":(cap/"ids.json").read_bytes()==(reference/trial/"ids.json").read_bytes()})
        mapping=json.loads((result/"a"/"ids.json").read_text())
        metrics=[];attribution=[]
        for scale in (1,2,4):
            for v in range(3):
                prefix=f"s{scale}-v{v}"
                for mode in MODES:
                    f=prefix+"-"+mode+".png"
                    a=result/"a"/f;b=result/"b"/f;old=reference/"a"/f
                    checks.append({"kind":"A/A","capture":f,"equal":a.read_bytes()==b.read_bytes()})
                    x,y=image(a),image(old)
                    checks.append({"kind":"split/grouped","capture":f,"equal":bool(np.array_equal(x,y)),"different_pixels":int(np.any(x!=y,axis=2).sum()),"max":int(np.abs(x.astype(np.int16)-y.astype(np.int16)).max())})
                mask_rgb=image(result/"a"/(prefix+"-mask.png"));mask=mask_rgb.max(axis=2)>127
                for route in ("self","cross"):
                    prior_mask=w/f"agl003/lod{lod}/{route}-{scale}/v{v}-mask.png"
                    checks.append({"kind":"original silhouette","route":route,"capture":prefix,"equal":bool(np.array_equal(mask_rgb,image(prior_mask)))})
                    ref=image(prior_mask.with_name(f"v{v}-lit.png"))
                    for architecture,mode in (("recovered","lit"),("pure","pure")):
                        candidate=image(result/"a"/(prefix+"-"+mode+".png"))
                        m=compare(ref,candidate,mask);m.update(architecture=architecture,route=route,scale=scale,view=v,status="PASS" if m["mae"]<=8 and m["p95"]<=32 else "FAIL");metrics.append(m)
                        if route=="cross":
                            h=identify(result/"a",prefix,mask,mapping,ref,candidate);h.update(architecture=architecture,scale=scale,view=v);attribution.append(h)
        if digest(asset)!=sha or any(digest(atlas/(c+".png"))!=h for c,h in hashes.items()) or page_hashes!={str(f.relative_to(pages)):digest(f) for f in pages.iterdir() if f.is_file()}:raise ValueError("input mutation")
        ok=all(x["equal"] for x in checks) and all(x["status"]=="PASS" for x in grid) and all(x["status"]=="PASS" for x in metrics if x["architecture"]=="recovered")
        receipt={"lod":lod,"checks":checks,"grid":grid,"metrics":metrics,"attribution":attribution,"status":"PASS" if ok else "FAIL","pure_status":"PASS" if all(x["status"]=="PASS" for x in metrics if x["architecture"]=="pure") else "FAIL","promotion":"BLOCKED"}
        (result/"receipt.json").write_text(json.dumps(receipt,indent=2));receipts.append(receipt)
    (out/"receipt.json").write_text(json.dumps(receipts,indent=2))
    if any(x["status"]!="PASS" for x in receipts):raise ValueError("grouped visual or grid comparison failed")
if __name__=="__main__":main()
