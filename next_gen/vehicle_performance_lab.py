"""Run paired native benchmarks on the four staged, hash-pinned private families.
Use the inventory runner first. No promotion, asset writes or package downloads.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
from statistics import median
from vehicle_batch_inventory import FLEET_LOCK, HERE, digest, validate_bridge
from asset_factory.secure_run import run
from asset_factory.validate_glb import require

COUNTS=(1,10,20,30,40)
SCRIPTS=("static_grid_batch.gd","dynamic_grid_batch.gd","lod_batch_groups.gd",
         "batch_inventory.gd","vehicle_performance_fixture.gd")

def check_report(data,family,count,mode,trial):
    require((data["family"],data["vehicles"],data["mode"],data["trial"])==(family,count,mode,trial),"trial identity")
    require(data["resolution"]==[1280,720] and data["warmup"]==60 and bool(data["adapter"]),"renderer scope")
    require(data["rollback"]=="PASS" and data["promotion"]=="BLOCKED","rollback or promotion")
    require(len(data["captures"])==3,"checkpoint coverage")
    for i,c in enumerate(data["captures"]):
        require(c["checkpoint"]==i and len(c["levels"])==4 and sum(c["levels"])==count,"LOD coverage")
        h=c["capture"]["sha256"]
        require(len(h)==64 and all(x in "0123456789abcdef" for x in h),"capture hash")
        require(c["capture"]["width"]==1280 and c["capture"]["height"]==720,"capture size")
    for k in ("frame_ms","sync_us","draw_calls","primitives"):
        v=data[k]
        require(len(v)==150 and all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in v),k)
        if k!="sync_us":
            require(all(x>0 for x in v),k+" nonpositive")
    for k in ("reported_video_bytes","reported_texture_bytes","reported_buffer_bytes"):
        require(type(data[k]) in (int,float) and math.isfinite(data[k]) and data[k]>=0,k)
    return data

def compare(a,b):
    require(a["adapter"]==b["adapter"] and a["godot"]==b["godot"],"runtime mismatch")
    for x,y in zip(a["captures"],b["captures"]):
        require(x["levels"]==y["levels"],"LOD drift")
        for k in ("sha256","width","height","format","primitives"):
            require(x["capture"][k]==y["capture"][k],"checkpoint mismatch: "+k)
    require(a["primitives"]==b["primitives"],"moving primitive mismatch")
    def metrics(d):
        v=sorted(d["frame_ms"])
        return {"p50_ms":median(v),"p95_ms":v[142],"draw_calls":median(d["draw_calls"]),
                "sync_us":median(d["sync_us"]), "reported_video_bytes":d["reported_video_bytes"],
                "reported_texture_bytes":d["reported_texture_bytes"],"reported_buffer_bytes":d["reported_buffer_bytes"]}
    before,after=metrics(a),metrics(b)
    return {"baseline":before,"batch":after,"exact_checkpoints":"PASS",
            "draw_calls_improved":after["draw_calls"]<before["draw_calls"],
            "p50_improved":after["p50_ms"]<before["p50_ms"],
            "p95_improved":after["p95_ms"]<before["p95_ms"],
            "batched_parts":[x["batched_parts"] for x in b["captures"]]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("staged",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("godot",type=Path)
    a=p.parse_args()
    staged=a.staged.resolve(strict=True)
    output=a.output.absolute()
    require(output.resolve()==output and not output.exists() and not output.is_relative_to(staged)
            and not staged.is_relative_to(output),"new separate output required")
    require(bool(os.environ.get("DISPLAY")),"graphical X11 runtime required")
    g=str(a.godot.resolve(strict=True))
    inv=json.loads((staged/"inventory.json").read_text())
    require(inv["fleet_complete"] and inv["staging_commit"]==FLEET_LOCK["staging_commit"],"complete pinned inventory required")
    for family,entry in FLEET_LOCK["families"].items():
        bridge=json.loads((staged/family/"reports/bridge.json").read_text())
        validate_bridge(family,bridge)
        for item in bridge["levels"]:
            require(digest(staged/family/item["path"])==item["sha256"],"staged input drift")
    output.mkdir()
    require(run([g,"--version"],output,output/"version.log",30).strip()=="4.7.2.stable.official.ed1daf0bf","pinned Godot version")
    results={}
    for family in FLEET_LOCK["families"]:
        # Add diagnostic scripts only to the disposable staged workspace.
        project=staged/family/"godot"
        for name in SCRIPTS:
            shutil.copyfile(HERE/"godot"/name,project/name)
        pairs=[]
        for count in COUNTS:
            for trial in (1,2,3):
                data={}
                for mode in (("baseline","batch") if trial!=2 else ("batch","baseline")):
                    stem=f"{family}-{count}-{trial}-{mode}"
                    report=output/(stem+".json")
                    log=run([g,"--path",str(project),"--resolution","1280x720","--audio-driver","Dummy",
                            "--script","res://vehicle_performance_fixture.gd","--",family,str(count),mode,str(trial),str(report)],
                            output,output/(stem+".log"),300)
                    require("APEX_VEHICLE_LAB PASS" in log and not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error")),"native lab failed")
                    data[mode]=check_report(json.loads(report.read_text()),family,count,mode,trial)
                pairs.append({"vehicles":count,"trial":trial,**compare(data["baseline"],data["batch"])})
        results[family]=pairs
        for level,h in enumerate(FLEET_LOCK["families"][family]["glb_sha256"]):
            require(digest(project/f"assets/apex-{family}-lod{level}.glb")==h,"post-run GLB drift")
    (output/"summary.json").write_text(json.dumps({"families":results,"scope":"isolated moving homogeneous grids, not race",
            "promotion":"BLOCKED"},indent=2,allow_nan=False)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
