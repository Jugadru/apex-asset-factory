"""Investigate raw Blender export byte drift without changing original assets."""
import json
import hashlib
from collections import Counter
from asset_factory.build import HERE,digest
from asset_factory.validate_glb import inspect
from asset_factory.lod import document_contract
from asset_factory.legacy_authored_chain import require,strict_log
from asset_factory.secure_run import run

ATTRS=("POSITION","NORMAL","TEXCOORD_0")

def fingerprint(doc,decoded):
    parts={}
    for node in doc["nodes"]:
        name=node["name"]
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            material=doc["materials"][prim["material"]]["name"]
            key=name+"/"+material
            require(key not in parts,"duplicate source primitive")
            attrs=[decoded[prim["attributes"][k]] for k in ATTRS]
            ids=[x[0] for x in decoded[prim["indices"]]]
            ordered=[];canonical=[]
            for j in range(0,len(ids),3):
                corners=tuple(tuple(v for arr in attrs for v in arr[i]) for i in ids[j:j+3])
                ordered.append(corners)
                canonical.append(min(corners[k:]+corners[:k] for k in range(3)))
            parts[key]={"triangles":len(ordered),"ordered":hashlib.sha256(json.dumps(ordered,separators=(",",":")).encode()).hexdigest(),
                        "oriented":hashlib.sha256(json.dumps(sorted(canonical),separators=(",",":")).encode()).hexdigest()}
    return parts

def describe(path,budget):
    qa,doc,decoded=inspect(path,budget)
    return {"sha256":qa["sha256"],"bytes":qa["bytes"],"triangles":qa["triangles"],
            "contract":document_contract(doc),"parts":fingerprint(doc,decoded)}

def compare(a,b):
    keys=set(a["parts"])|set(b["parts"])
    changed=sorted(k for k in keys if a["parts"].get(k,{}).get("oriented")!=b["parts"].get(k,{}).get("oriented"))
    order=sorted(k for k in keys if a["parts"].get(k,{}).get("ordered")!=b["parts"].get(k,{}).get("ordered"))
    return {"byte_exact":a["sha256"]==b["sha256"],"sha256_a":a["sha256"],"sha256_b":b["sha256"],
            "document_contract_exact":a["contract"]==b["contract"],"oriented_corner_drift":changed,
            "ordered_corner_drift":order,"triangles_exact":a["triangles"]==b["triangles"]}

def investigate(args,original,work):
    work.mkdir()
    request=original.parent.parent/"request.json"
    budget=json.loads(request.read_text())["triangle_budget"]
    original_sha=digest(original);request_sha=digest(request)
    source=describe(original,budget);reports={};files={}
    for mode,threads in (("default",[]),("serial",["--threads","1"])):
        for trial in ("a","b"):
            name=mode+"-"+trial
            out=work/(name+".glb")
            strict_log(run([args.blender,"--background","--factory-startup",*threads,
                "--python-exit-code","1","--python",str(HERE/"openwheel_detail_vehicle.py"),
                "--","--request",str(request),"--output",str(out),"--derived-lod","1"],work,work/(name+".log"),180))
            files[name]=describe(out,budget)
        a,b=(files[mode+"-"+t] for t in ("a","b"))
        reports[mode]={"aa":compare(a,b),"original_a":compare(source,a),"original_b":compare(source,b)}
    require(digest(original)==original_sha and digest(request)==request_sha,"raw export probe mutated source")
    receipt={"status":"MEASURED","source_sha256":original_sha,"modes":reports,
             "default_vs_serial":compare(files["default-a"],files["serial-a"]),
             "promotion":"BLOCKED","scope":"raw exporter diagnosis only; no baseline replacement"}
    (work/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False))
    print("APEX_STEERING_RAW_EXPORT_DRIFT "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return receipt
