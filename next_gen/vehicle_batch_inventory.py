"""Inventory homologated private Next-Gen packages without modifying assets.

The caller supplies extracted exact-hash packages and the pinned Godot binary.
No downloads, publication, or inferred approval of static parts.
"""
import argparse
import json
from pathlib import Path
import shutil
import os

from integrate import stage,VEHICLES,digest
from asset_factory.secure_run import run
from asset_factory.validate_glb import require

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("packages",type=Path)
    p.add_argument("workspace",type=Path)
    p.add_argument("godot",type=Path)
    a=p.parse_args()
    w=a.workspace.absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace")
    g=str(a.godot.resolve(strict=True))
    packages=a.packages.resolve(strict=True)
    require(bool(os.environ.get("DISPLAY")), "X11 DISPLAY required; use a local graphical session or xvfb-run")
    require(not w.is_relative_to(packages) and not packages.is_relative_to(w),"workspace must be separate from source packages")
    w.mkdir()
    version=run([g,"--version"],w,w/"version.log",30)
    require(version.strip()=="4.7.2.stable.official.ed1daf0bf","pinned Godot version required")
    results={}
    for family,source in VEHICLES.items():
        out=w/family
        stage(packages/source,out,family)
        project=out/"godot"
        for name in ("static_grid_batch.gd","batch_inventory.gd","vehicle_batch_inventory.gd"):
            shutil.copyfile(HERE/"godot"/name,project/name)
        log=run([g,"--headless","--editor","--import","--path",str(project)],out/"logs",out/"logs/inventory-import.log",120)
        require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error")),"inventory import error")
        report=out/"reports"/"batch-inventory.json"
        log=run([g,"--path",str(project),"--audio-driver","Dummy","--script","res://vehicle_batch_inventory.gd","--",family,str(report)],out/"logs",out/"logs/batch-inventory.log",120)
        require("APEX_BATCH_INVENTORY PASS "+family in log and "ERROR:" not in log,"native inventory failed")
        data=json.loads(report.read_text())
        bridge=json.loads((out/"reports/bridge.json").read_text())
        require(data["family"]==family and [r["level"] for r in data["levels"]]==[0,1,2,3],"inventory coverage")
        require(bool(data.get("adapter")), "renderer identity required")
        for level in data["levels"]:
            profiles=level["profiles"]
            require(set(profiles)=={"strict","shadows","shadows_multi_surface"},"profile coverage")
            require(all(p["vehicles"]==40 and p["static_certification"]=="NOT_RUN" for p in profiles.values()),"inventory scope")
            require(len({p["parts"] for p in profiles.values()})==1 and len({p["surfaces"] for p in profiles.values()})==1,"profile counts diverge")
        for item in bridge["levels"]:
            require(digest(out/item["path"])==item["sha256"],"homologated GLB changed")
        data["source_manifest_sha256"]=bridge["source_manifest_sha256"]
        data["glb_sha256"]=[r["sha256"] for r in bridge["levels"]]
        results[family]=data
    (w/"inventory.json").write_text(json.dumps({"families":results,"promotion":"BLOCKED"},indent=2,sort_keys=True,allow_nan=False)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
