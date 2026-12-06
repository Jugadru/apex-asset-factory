"""Investigate raw Blender export byte drift without changing original assets."""
import json
import hashlib
from pathlib import Path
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


def component_rows(path,budget,name):
    _,doc,decoded=inspect(path,budget)
    node=next(n for n in doc["nodes"] if n["name"]==name)
    prim,=doc["meshes"][node["mesh"]]["primitives"]
    pos,norm,uv=(decoded[prim["attributes"][k]] for k in ATTRS)
    ids=[r[0] for r in decoded[prim["indices"]]]
    return [tuple((pos[i],norm[i],uv[i]) for i in ids[j:j+3]) for j in range(0,len(ids),3)]

def seat_rows(path,budget):return component_rows(path,budget,"Cockpit_Seat")

def seat_compare(a,b):
    def canonical(tri):return min(tri[i:]+tri[:i] for i in range(3))
    def index(tris):
        by={}
        for tri in tris:
            for p,n,u in tri:by.setdefault(p,set()).add((n,u))
        return by
    pa,pb=index(a),index(b)
    ca=Counter(canonical(tuple(p for p,n,u in t)) for t in a)
    cb=Counter(canonical(tuple(p for p,n,u in t)) for t in b)
    removed=list((ca-cb).elements());added=list((cb-ca).elements())
    common=pa.keys()&pb.keys()
    norm_changed=[p for p in sorted(common) if {n for n,u in pa[p]}!={n for n,u in pb[p]}]
    uv_changed=[p for p in sorted(common) if {u for n,u in pa[p]}!={u for n,u in pb[p]}]
    def edges(tris):
        return Counter(tuple(sorted((t[i],t[(i+1)%3]))) for t in tris for i in range(3))
    ea,eb=edges(list(ca.elements())),edges(list(cb.elements()))
    return {"triangles_a":len(a),"triangles_b":len(b),"positions_a":len(pa),"positions_b":len(pb),
            "position_set_exact":pa.keys()==pb.keys(),"positions_only_a":sorted(pa.keys()-pb.keys()),
            "positions_only_b":sorted(pb.keys()-pa.keys()),"normal_positions_changed":norm_changed,
            "uv_positions_changed":uv_changed,"removed_oriented_triangles":removed,"added_oriented_triangles":added,
            "removed_edges":[[k,v] for k,v in sorted((ea-eb).items())],
            "added_edges":[[k,v] for k,v in sorted((eb-ea).items())],
            "attribute_set_exact":pa==pb}

def component_differences(a,b,pa,pb,budget):
    delta=compare(a,b)
    detail={}
    for key in delta["oriented_corner_drift"]:
        name=key.rsplit("/",1)[0]
        detail[key]=seat_compare(component_rows(pa,budget,name),component_rows(pb,budget,name))
    return delta|{"component_details":detail}

def bevel_experiment(args,work,request,budget):
    import os
    import platform
    sub=work/"bevel-stages";sub.mkdir()
    source_hash=digest(request)
    modes={}
    for name,threads in (("default",[]),("serial",["--threads","1"])):
        for trial in ("a","b"):
            k=name+"-"+trial;out=sub/(k+".glb")
            strict_log(run([args.blender,"--background","--factory-startup",*threads,
                "--python-exit-code","1","--python",str(HERE/"connected_uv2_bevel_determinism_blender.py"),
                "--",str(request),str(out)],sub,sub/(k+".log"),180))
            paths={suffix:sub/(k+suffix+".glb") for suffix in ("","-repeat","-candidate","-candidate-repeat","-restored")}
            docs={suffix:describe(p,budget) for suffix,p in paths.items()}
            receipt=json.loads(out.with_suffix(".json").read_text())
            base=docs[""];candidate=docs["-candidate"]
            delta=component_differences(base,candidate,paths[""],paths["-candidate"],budget)
            modes[k]={"paths":paths,"docs":docs,"stages":receipt["stages"],
                "policies":receipt["policies"],"intervention":delta,
                "original_repeat":compare(base,docs["-repeat"]),
                "candidate_repeat":compare(candidate,docs["-candidate-repeat"]),
                "restored":compare(base,docs["-restored"])}
    def stage_compare(x,y):
        out={}
        for name in sorted(set(x)|set(y)):
            for stage in sorted(set(x.get(name,{}))|set(y.get(name,{}))):
                a=x.get(name,{}).get(stage,{});b=y.get(name,{}).get(stage,{})
                delta=[k for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)]
                if delta:out.setdefault(name,{})[stage]=delta
        return out
    comparisons={}
    for x,y in (("default-a","default-b"),("serial-a","serial-b"),("default-a","serial-a")):
        a,b=modes[x],modes[y]
        comparisons[x+"/"+y]={
            "stages":stage_compare(a["stages"],b["stages"]),
            "original":component_differences(a["docs"][""],b["docs"][""],a["paths"][""],b["paths"][""],budget),
            "candidate":component_differences(a["docs"]["-candidate"],b["docs"]["-candidate"],a["paths"]["-candidate"],b["paths"]["-candidate"],budget)}
    rows={k:{a:b for a,b in v.items() if a not in ("paths","docs","stages")} for k,v in modes.items()}
    # Candidate identity is deliberately a separate diagnostic, not a new
    # historical baseline. Exact corner differences are never normalized away.
    require(digest(request)==source_hash,"bevel probe request mutated")
    cpu=Path("/proc/cpuinfo").read_text(errors="replace").split("\n\n")[0]
    receipt={"status":"MEASURED","cpu":{k:v.strip() for l in cpu.splitlines() if ":" in l
               for k,v in [l.split(":",1)] if k.strip() in ("vendor_id","model name","flags")},
        "platform":platform.platform(),"affinity":sorted(os.sched_getaffinity(0)),
        "comparisons":comparisons,"runs":rows,"promotion":"BLOCKED"}
    (sub/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,allow_nan=False))
    # Bound log size: print exact deltas for any changed component.
    print("APEX_BEVEL_DETERMINISM "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return receipt

def investigate(args,original,work):
    work.mkdir()
    request=original.parent.parent/"request.json"
    budget=json.loads(request.read_text())["triangle_budget"]
    original_sha=digest(original);request_sha=digest(request)
    source=describe(original,budget);reports={};files={};seat=seat_rows(original,budget);paths={}
    historical="17a064ed89c3e863c1eee7931bce8b5a8ff9ee92f53390c2a401e8ce652c4f0f"
    for mode,threads in (("default",[]),("serial",["--threads","1"])):
        for trial in ("a","b"):
            name=mode+"-"+trial
            out=work/(name+".glb")
            strict_log(run([args.blender,"--background","--factory-startup",*threads,
                "--python-exit-code","1","--python",str(HERE/"openwheel_detail_vehicle.py"),
                "--","--request",str(request),"--output",str(out),"--derived-lod","1"],work,work/(name+".log"),180))
            files[name]=describe(out,budget);paths[name]=out
        a,b=(files[mode+"-"+t] for t in ("a","b"))
        reports[mode]={"aa":compare(a,b),"original_a":compare(source,a),"original_b":compare(source,b)}
    # Fixed candidate triangulation in a separate adapter, not a replacement
    # for the historical source. Compare two independent processes.
    for trial in ("a","b"):
        name="explicit-"+trial;out=work/(name+".glb")
        strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_seat_triangulation_blender.py"),
            "--",str(request),str(out)],work,work/(name+".log"),180))
        files[name]=describe(out,budget);paths[name]=out
    explicit=compare(files["explicit-a"],files["explicit-b"])
    paired={}
    for trial in ("a","b"):
        name="explicit-"+trial
        for suffix in ("base-a","base-b","repeat","restored"):
            k=name+"-"+suffix;paths[k]=work/(k+".glb");files[k]=describe(paths[k],budget)
        before=files[name+"-base-a"];after=files[name]
        delta=compare(before,after)
        paired[trial]={"baseline_repeat":compare(before,files[name+"-base-b"]),
            "candidate_repeat":compare(after,files[name+"-repeat"]),
            "restored":compare(before,files[name+"-restored"]),
            "intervention":delta,
            "seat_detail":seat_compare(seat_rows(paths[name+"-base-a"],budget),seat_rows(paths[name],budget))}
    reports["explicit"]={"aa":explicit,"original_a":compare(source,files["explicit-a"]),
                         "historical_sha_exact":files["explicit-a"]["sha256"]==historical,
                         "seat_detail":seat_compare(seat,seat_rows(paths["explicit-a"],budget)),
                         "paired":paired}
    gate=explicit["byte_exact"] and explicit["document_contract_exact"] and explicit["triangles_exact"]
    for v in paired.values():
        gate=gate and all(v[k]["byte_exact"] for k in ("baseline_repeat","candidate_repeat","restored"))
        d=v["intervention"];gate=gate and d["document_contract_exact"] and d["triangles_exact"] and set(d["oriented_corner_drift"])<={"Cockpit_Seat/carbon"}
        gate=gate and v["seat_detail"]["position_set_exact"]
    reports["explicit"]["qualification"]="PASS" if gate else "FAIL"
    detail=seat_compare(seat,seat_rows(paths["default-a"],budget))
    all_components=component_differences(files["default-a"],files["serial-a"],paths["default-a"],paths["serial-a"],budget)
    bevel=bevel_experiment(args,work,request,budget)
    from asset_factory.connected_uv2_uv0_history import investigate as uv_probe
    observed={k:v for k,v in paths.items() if k.startswith(("default-","serial-"))}
    observed.update({"bevel-"+k:work/"bevel-stages"/(k+".glb")
                     for k in ("default-a","default-b","serial-a","serial-b")})
    observed.update({"paired-"+k:paths[k] for k in ("explicit-a-base-a","explicit-b-base-a")})
    uv=uv_probe(args,work,request,budget,original,observed,historical)
    require(digest(original)==original_sha and digest(request)==request_sha,"raw export probe mutated source")
    receipt={"status":"MEASURED","explicit_qualification":"PASS" if gate else "FAIL","source_sha256":original_sha,"modes":reports,
             "default_vs_serial":compare(files["default-a"],files["serial-a"]),
             "seat_detail":detail,"all_component_drift":all_components,"bevel_experiment":bevel,"uv0_stage_probe":uv,
             "historical_raw_sha256":historical,
             "historical_raw_reproduced":any(v["sha256"]==historical for v in files.values()),
             "promotion":"BLOCKED","scope":"raw exporter diagnosis only; no baseline replacement"}
    (work/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False))
    print("APEX_STEERING_RAW_EXPORT_DRIFT "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return receipt
