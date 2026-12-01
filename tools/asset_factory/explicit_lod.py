"""Explicit vehicle LOD bundle contract. Experimental, never a promotion receipt."""
import argparse
import json
import math
from pathlib import Path
import re

from asset_factory.validate_glb import inspect, require, unique, reject_constant

from asset_factory.authored_mesh_contract import (
    DEFAULT_THRESHOLDS, DEFAULT_HYSTERESIS, LEVELS, number, validate_policy, select_level,
)


def verify_manifest(manifest):
    """Verify actual untextured GLBs (UV2 required), not asserted native reports."""
    p=Path(manifest).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size<=65536,"regular manifest required")
    data=json.loads(p.read_text(),object_pairs_hook=unique,parse_constant=reject_constant)
    require(type(data) is dict and set(data)=={"schema","vehicle_id","license","thresholds_m","hysteresis_m","levels"},"manifest fields")
    require(type(data["schema"]) is int and data["schema"]==1 and data["license"]=="ORIGINAL","schema or license")
    require(type(data["vehicle_id"]) is str and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",data["vehicle_id"]),"vehicle id")
    validate_policy(data["thresholds_m"],data["hysteresis_m"])
    levels=data["levels"]
    require(type(levels) is list and len(levels)==LEVELS,"four authored LOD assets required")
    receipts=[];previous=None;hashes=set();reference=None
    for index,entry in enumerate(levels):
        require(type(entry) is dict and set(entry)=={"level","file","sha256","triangle_budget"},"level fields")
        require(type(entry["level"]) is int and entry["level"]==index and entry["file"]==f"lod{index}.glb","ordered canonical level file required")
        require(type(entry["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}",entry["sha256"]),"asset SHA-256")
        asset=p.parent/entry["file"]
        require(asset.resolve()==asset,"symlink asset refused")
        qa,doc,_=inspect(asset,entry["triangle_budget"],allow_uv2=True)
        require(qa["sha256"]==entry["sha256"] and qa["sha256"] not in hashes,"asset hash mismatch or duplicate")
        hashes.add(qa["sha256"])
        require(previous is None or qa["triangles"]<previous,"triangle counts must strictly decrease")
        previous=qa["triangles"]
        # Strict name and local transform contract for the four animated wheel pivots.
        pivots={n["name"]:{k:n.get(k,d) for k,d in (("translation",[0,0,0]),("rotation",[0,0,0,1]),("scale",[1,1,1]))}
                for n in doc["nodes"] if n.get("name") in qa["wheel_nodes"]}
        if reference is None:reference=pivots
        require(pivots==reference,"local wheel pivot drift")
        receipts.append({"level":index,"triangles":previous,"sha256":qa["sha256"],"bytes":qa["bytes"]})
    return {"status":"STRUCTURAL_PASS","vehicle_id":data["vehicle_id"],"levels":receipts,
            "native_uv_tangents":"NOT_RUN","world_pivots":"NOT_RUN","visual":"NOT_RUN",
            "performance":"NOT_RUN","promotion":"BLOCKED"}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args=parser.parse_args()
    try:
        print(json.dumps(verify_manifest(args.manifest),allow_nan=False,indent=2))
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as exc:
        print(json.dumps({"status":"FAIL","error":str(exc),"promotion":"BLOCKED"}))
        raise SystemExit(1)
