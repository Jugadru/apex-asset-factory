"""Inventory homologated private Next-Gen packages without modifying assets.

The caller supplies extracted exact-hash packages and the pinned Godot binary.
No downloads, publication, or inferred approval of static parts.
"""
import argparse
import json
from pathlib import Path
import shutil
import os
import subprocess
import sys

from integrate import stage,VEHICLES,digest
from asset_factory.secure_run import run
from asset_factory.validate_glb import require

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
FLEET_LOCK=json.loads((HERE/"batch-fleet-lock.json").read_text())

def pinned_file(root, name, expected):
    path=root/name
    require(path.is_file() and path.resolve()==path,"missing or linked input: "+str(path))
    require(digest(path)==expected,"input hash mismatch: "+str(path))

def preflight(packages, families):
    for family,source in families.items():
        entry=FLEET_LOCK["families"][family]
        require(entry["directory"]==source,"fleet directory mismatch")
        root=packages/source
        require(root.is_dir() and root.resolve()==root,"missing or linked package: "+str(root))
        pinned_file(root,"MANIFESTO.json",entry["manifest_sha256"])
        for level,checksum in enumerate(entry["glb_sha256"]):
            pinned_file(root,f"godot/assets/apex-{family}-lod{level}.glb",checksum)

def verify_checkout(checkout):
    checkout=checkout.resolve(strict=True)
    def git(*args):
        return subprocess.check_output(["git","-C",str(checkout),*args],
            text=True,timeout=30).strip()
    require(git("rev-parse","HEAD")==FLEET_LOCK["staging_commit"],"staging commit mismatch")
    require(not git("status","--porcelain","--untracked-files=all"),"staging checkout must be clean")
    return checkout

def validate_bridge(family,bridge):
    entry=FLEET_LOCK["families"][family]
    require(bridge["vehicle"]==family and bridge["portable"]=="BYTE_IDENTICAL","bridge identity")
    require(bridge["source_manifest_sha256"]==entry["manifest_sha256"],"bridge manifest mismatch")
    require([r["level"] for r in bridge["levels"]]==[0,1,2,3],"bridge LOD coverage")
    require([r["path"] for r in bridge["levels"]]==[f"godot/assets/apex-{family}-lod{i}.glb" for i in range(4)],"bridge paths")
    require([r["sha256"] for r in bridge["levels"]]==entry["glb_sha256"],"bridge GLB hashes")

def external_stage(checkout,packages,out,family,work):
    script=checkout/"next_gen/integrate.py"
    # Isolated interpreter; add only the explicit trusted checkout paths.
    bootstrap="import sys,runpy; sys.path[:0]=sys.argv[1:3]; sys.argv=sys.argv[3:]; runpy.run_path(sys.argv[0],run_name='__main__')"
    run([sys.executable,"-I","-B","-c",bootstrap,str(checkout/"tools"),str(checkout/"next_gen"),
         str(script),str(packages),str(out),family],work,work/f"stage-{family}.log",180)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("packages",type=Path)
    p.add_argument("workspace",type=Path)
    p.add_argument("godot",type=Path)
    p.add_argument("--staging-checkout",type=Path,help="clean pinned PR25 checkout; required for all four families")
    a=p.parse_args()
    w=a.workspace.absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace")
    g=str(a.godot.resolve(strict=True))
    packages=a.packages.resolve(strict=True)
    require(bool(os.environ.get("DISPLAY")), "X11 DISPLAY required; use a local graphical session or xvfb-run")
    require(not w.is_relative_to(packages) and not packages.is_relative_to(w),"workspace must be separate from source packages")
    checkout=verify_checkout(a.staging_checkout) if a.staging_checkout else None
    families={key:entry["directory"] for key,entry in FLEET_LOCK["families"].items()} if checkout else VEHICLES
    if checkout:
        require(not w.is_relative_to(checkout) and not checkout.is_relative_to(w),"workspace must be separate from staging checkout")
    preflight(packages,families)
    w.mkdir()
    version=run([g,"--version"],w,w/"version.log",30)
    require(version.strip()=="4.7.2.stable.official.ed1daf0bf","pinned Godot version required")
    results={}
    for family,source in families.items():
        out=w/family
        if checkout:
            external_stage(checkout,packages,out,family,w)
        else:
            stage(packages/source,out,family)
        bridge=json.loads((out/"reports/bridge.json").read_text())
        validate_bridge(family,bridge)
        project=out/"godot"
        for name in ("static_grid_batch.gd","batch_inventory.gd","vehicle_batch_inventory.gd"):
            shutil.copyfile(HERE/"godot"/name,project/name)
        log=run([g,"--headless","--editor","--import","--path",str(project)],out/"logs",out/"logs/inventory-import.log",120)
        require(not any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error")),"inventory import error")
        report=out/"reports"/"batch-inventory.json"
        log=run([g,"--path",str(project),"--audio-driver","Dummy","--script","res://vehicle_batch_inventory.gd","--",family,str(report)],out/"logs",out/"logs/batch-inventory.log",120)
        require("APEX_BATCH_INVENTORY PASS "+family in log and "ERROR:" not in log,"native inventory failed")
        data=json.loads(report.read_text())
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
    (w/"inventory.json").write_text(json.dumps({"families":results,"fleet_complete":set(results)==set(FLEET_LOCK["families"]),"staging_commit":FLEET_LOCK["staging_commit"] if checkout else None,"promotion":"BLOCKED"},indent=2,sort_keys=True,allow_nan=False)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
