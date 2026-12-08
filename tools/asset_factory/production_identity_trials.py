"""Bounded production-only identity diagnosis; no changes to the locked assets.

Two independent default and two independent single-thread exports per affected
level, all executed and retained as receipts. No retry-until-green, no mutation
of a generated GLB and no release or artifact upload of candidate bytes.
"""
import hashlib
import itertools
import json
import struct
from types import SimpleNamespace
from asset_factory.build import HERE,build,digest,read_request
from asset_factory.validate_glb import inspect
from asset_factory.uv_repair import repair
from asset_factory.legacy_authored_chain import require
from asset_factory.production_review_manifest import inspect_review_glb,articulation,verify_articulation
from asset_factory.legacy_compat_chain import verify_compatibility_profile
from asset_factory.connected_uv2_uv0_history import recover,uv_offsets

# From native level receipts of run 47890157754, source SHA 20d452a.
# These are the pre-atlas repaired GLB digests, not substitute approval hashes.
PRE_ATLAS={
    ("gt",1):"8b0d1bca5805994d3d9121643dd5b10d8665a910e64cd611b564cc459fe80fdd",
    ("endurance",0):"ba668a529ae7e63e5c3a73277d265e53f07a65e97a6554abe3b303af74c58b2c",
    ("endurance",1):"1025b12594e99a691e8430a5b3eb6d6291248fb2bc2175b6ad7d876900c59c98",
}
TRIALS=(("default-a",None),("default-b",None),("serial-a",1),("serial-b",1))
ATTRS=("POSITION","NORMAL","TEXCOORD_0")

def primitives(doc,decoded):
    result={}
    for node in doc["nodes"]:
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            key=(node["name"],doc["materials"][prim["material"]]["name"])
            require(key not in result,"duplicate raw component/material")
            result[key]={k:decoded[prim["attributes"][k]] for k in ATTRS}
            result[key]["indices"]=decoded[prim["indices"]]
    return result

def field_delta(a,b,field):
    if len(a)!=len(b):return {"rows_a":len(a),"rows_b":len(b),"status":"COUNT_DRIFT"}
    if field=="indices":
        count=sum(x!=y for x,y in zip(a,b))
        return {"changed_rows":count,"rows":len(a),"status":"DIFFERENT" if count else "EXACT"}
    count=words=0;maximum=0.0;examples=[]
    for i,(x,y) in enumerate(zip(a,b)):
        changed=False
        for j,(u,v) in enumerate(zip(x,y)):
            aa,bb=struct.pack("<f",u),struct.pack("<f",v)
            if aa!=bb:
                changed=True;words+=1;maximum=max(maximum,abs(u-v))
                if len(examples)<8:examples.append({"row":i,"axis":j,"a":aa.hex(),"b":bb.hex(),"delta":abs(u-v)})
        count+=changed
    return {"rows":len(a),"changed_rows":count,"changed_words":words,"max_abs_delta":maximum,
            "examples":examples,"status":"DIFFERENT" if words else "EXACT"}

def compare(a,b,budget):
    qa,ad,ax=inspect(a,budget);qb,bd,bx=inspect(b,budget)
    ap,bp=primitives(ad,ax),primitives(bd,bx)
    require(ap.keys()==bp.keys(),"raw component/material coverage drift")
    rows=[]
    for key in sorted(ap):
        fields={k:field_delta(ap[key][k],bp[key][k],k) for k in (*ATTRS,"indices")}
        if any(v["status"]!="EXACT" for v in fields.values()):
            rows.append({"component":key[0],"material":key[1],"fields":fields})
    return {"sha_a":qa["sha256"],"sha_b":qb["sha256"],
            "json_equal":ad==bd,"changed_document_keys":sorted(k for k in ad.keys()|bd.keys() if ad.get(k)!=bd.get(k)),
            "changed_components":rows,"status":"EXACT" if qa["sha256"]==qb["sha256"] else "DIFFERENT"}

def masked_layout(raw,mapping):
    data=bytearray(raw)
    for offset in mapping:data[offset:offset+4]=bytes(4)
    return hashlib.sha256(data).hexdigest()

def verify_observed_repaired(reference,recovered,observations,budget,target):
    """Independently verify an archival copy; only recorded UV words may vary."""
    raw,mapping=uv_offsets(reference,budget)
    candidate,cm=uv_offsets(recovered,budget)
    layout=masked_layout(raw,mapping)
    require(cm==mapping and masked_layout(candidate,cm)==layout,"non-UV archival drift")
    require(hashlib.sha256(candidate).hexdigest()==target,"archival pre-atlas hash mismatch")
    variants=[]
    for path in observations:
        payload,pm=uv_offsets(path,budget)
        if pm==mapping and masked_layout(payload,pm)==layout:
            variants.append(payload)
    require(bool(variants),"no matching observed layout")
    changes=[]
    for off,key in sorted(mapping.items()):
        if candidate[off:off+4]==raw[off:off+4]:continue
        require(any(v[off:off+4]==candidate[off:off+4] for v in variants),"unobserved archival UV word")
        changes.append({"offset":off,"corner":key,"before":raw[off:off+4].hex(),"after":candidate[off:off+4].hex()})
    return {"status":"PASS","scope":"exact archival pre-atlas copy; not deterministic export",
            "reference_sha256":hashlib.sha256(raw).hexdigest(),"sha256":target,
            "masked_layout_sha256":layout,"observations":len(variants),"changed_words":changes}

def recover_mixed_endurance(paths,reference,budget,target,out,prior):
    """Production-only search of one/two mixed observed UV component blocks."""
    raw,mapping=uv_offsets(reference,budget)
    layout=masked_layout(raw,mapping)
    result={"status":"BOUNDED_SKIP","attempted":0,"layout":layout,"tiers":{},
            "expected_sha256":target,"scope":"observed UV words only; exact hash required"}
    rows=[r for r in prior["groups"] if r["layout"]==layout]
    if len(rows)!=1:
        result["reason"]="reference layout not uniquely observed";return result
    row=rows[0]
    groups={}
    for word in row["variable_words"]:
        offset=word["offset"]
        require(tuple(word["corner"])==mapping.get(offset),"archival UV offset drift")
        groups.setdefault(mapping[offset][0],[]).append(offset)
    if len(groups)!=6 or any(len(v)!=4 for v in groups.values()):
        result["reason"]="not the declared six four-word blocks";return result
    observations=[]
    for path in paths.values():
        data,other=uv_offsets(path,budget)
        if other==mapping and masked_layout(data,other)==layout:
            observations.append(data)
    blocks=[]
    for offsets in sorted(tuple(sorted(v)) for v in groups.values()):
        observed=sorted({tuple(data[o:o+4] for o in offsets) for data in observations})
        if len(observed)!=2 or any(a==b for a,b in zip(*observed)):
            result["reason"]="not two complementary observed component vectors";return result
        mixed=tuple(v for v in itertools.product(*zip(*observed)) if v not in observed)
        require(len(mixed)==14,"mixed component coverage")
        blocks.append((offsets,observed,mixed))
    total=6*14*2**5+15*14**2*2**4
    from asset_factory.connected_uv2_uv0_history import MAX_COMBINATIONS
    if total>MAX_COMBINATIONS-row["attempted"]:
        result["reason"]="existing per-layout budget";return result
    result.update(status="NO_MATCH",combinations=total,prior_attempted=row["attempted"])
    data=bytearray(raw)
    start=min(o for offsets,_,_ in blocks for o in offsets)
    prefix=hashlib.sha256(memoryview(raw)[:start])
    tail=memoryview(data)[start:]
    for tier in (1,2):
        result["tiers"][str(tier)]=0
        for selected in itertools.combinations(range(len(blocks)),tier):
            vectors=(mixed if i in selected else observed for i,(_,observed,mixed) in enumerate(blocks))
            for values in itertools.product(*vectors):
                for (offsets,_,_),vector in zip(blocks,values):
                    for off,value in zip(offsets,vector):data[off:off+4]=value
                result["attempted"]+=1
                result["tiers"][str(tier)]+=1
                h=prefix.copy();h.update(tail)
                if h.hexdigest()!=target:continue
                require(hashlib.sha256(data).hexdigest()==target,"whole file identity mismatch")
                with out.open("xb") as f:f.write(data)
                require(digest(out)==target,"mixed recovery reread mismatch")
                result.update(status="PASS",selected=[{"offset":o,"bits":data[o:o+4].hex()}
                    for offsets,_,_ in blocks for o in offsets])
                return result
    require(result["attempted"]==total,"mixed search count mismatch")
    return result

def run_trials(args,w,expected,actual,locked_motion):
    level=expected["level"];target=PRE_ATLAS[(args.family,level)]
    request=HERE/("demo_wheel_"+args.family+".json")
    budget=read_request(request)["triangle_budget"]
    loc=w/"identity-diagnostics"/f"lod{level}";loc.mkdir(parents=True)
    original=w/"source"/f"lod{level}"/"staging"/"asset.glb"
    original_repaired=w/f"level{level}"/"baseline"/"repaired.glb"
    result={"level":level,"locked_pre_atlas_sha256":target,
            "original_raw_sha256":digest(original),"original_pre_atlas_sha256":digest(original_repaired),
            "trials":[],"comparisons":{},"recovery":"NOT_NEEDED" if actual["sha256"]==expected["sha256"] else "NOT_RECOVERED",
            "status":"INCONCLUSIVE","publication":"BLOCKED","promotion":"BLOCKED"}
    paths={};repaired_paths={"original":original_repaired};eligible=[];recovered=None
    try:
        # Run every declared trial, independent of identity matches.
        for label,threads in TRIALS:
            trial={"name":label,"threads":"default" if threads is None else threads,"status":"FAIL"}
            result["trials"].append(trial)
            try:
                source=loc/label
                report=build(request,args.blender,args.godot,source,False,derived_lod=level,blender_threads=threads)
                require(report["status"]=="BUILT","controlled build: "+str(report.get("error")))
                raw=source/"staging"/"asset.glb"
                repaired=loc/(label+"-repaired.glb")
                rr=repair(raw,repaired,digest(raw),budget)
                trial.update(raw_sha256=digest(raw),pre_atlas_sha256=rr["sha256"],
                    raw_delta=compare(original,raw,budget),repair_delta=compare(original_repaired,repaired,budget),
                    locked_pre_atlas_match=rr["sha256"]==target,status="PASS")
                paths[label]=raw;repaired_paths[label]=repaired
                if rr["sha256"]==target:eligible.append((label,source))
            except Exception as exc:trial["error"]=str(exc)
        for a,b in (("default-a","default-b"),("serial-a","serial-b"),("default-a","serial-a")):
            if a in paths and b in paths:
                result["comparisons"][a+"/"+b]=compare(paths[a],paths[b],budget)
        result["status"]="MEASURED" if all(t["status"]=="PASS" for t in result["trials"]) else "INCONCLUSIVE"
        archival=None
        if actual["sha256"]!=expected["sha256"] and not eligible and result["status"]=="MEASURED":
            # Reuse the bounded historical search (whole observed components,
            # then correlated groups). Never guess new float words or modify originals.
            if args.family=="endurance" and level==1:
                from asset_factory.production_archived_uv0 import restore_endurance_observations
                prior,receipt=restore_endurance_observations({"original":original,**paths},loc,budget)
                result["prior_observations"]=receipt
                repaired_paths.update(prior)
            elif args.family=="endurance" and level==0:
                from asset_factory.production_archived_uv0 import restore_endurance_lod0
                prior,receipt=restore_endurance_lod0({"original":original,**paths},loc,budget)
                result["prior_observations"]=receipt
                repaired_paths.update(prior)
            elif args.family=="gt" and level==1:
                from asset_factory.production_archived_uv0 import restore_gt1_observation
                prior,receipt=restore_gt1_observation({"original":original,**paths},loc,budget)
                result["prior_observations"]=receipt
                repaired_paths.update(prior)
            path=loc/"archival-pre-atlas.glb"
            before={k:digest(v) for k,v in repaired_paths.items()}
            exact_receipt=result.get("prior_observations",{}).get("exact_pre_atlas",{})
            if exact_receipt.get("status")=="PASS":
                exact_path=loc/("gt1-archived-witness-repaired.glb" if args.family=="gt" else
                                "lod0-local-witness-repaired.glb" if level==0 else "exact-target-repaired.glb")
                require(exact_receipt["path"]==exact_path.name
                        and exact_receipt["sha256"]==target==digest(exact_path),"local exact pre-atlas receipt")
                with path.open("xb") as f:f.write(exact_path.read_bytes())
                require(digest(path)==target,"local exact pre-atlas copy")
                result["archival_search"]={"status":"PASS","method":"AUTHENTICATED_LOCAL_OBSERVATION",
                    "expected_sha256":target,"groups":[],"recovered_copy":path.name,
                    "publication":"BLOCKED"}
            else:
                result["archival_search"]=recover(repaired_paths,budget,target,path)
            if (result["archival_search"]["status"]!="PASS"
                    and args.family=="endurance" and level==1):
                result["mixed_search"]=recover_mixed_endurance(repaired_paths,original_repaired,
                    budget,target,path,result["archival_search"])
            require(before=={k:digest(v) for k,v in repaired_paths.items()},"observed repaired bytes mutated")
            if (result["archival_search"]["status"]=="PASS"
                    or result.get("mixed_search",{}).get("status")=="PASS"):
                result["archival_verification"]=verify_observed_repaired(original_repaired,path,
                    list(repaired_paths.values()),budget,target)
                archival={"family":args.family,"level":level,"path":path,
                          "observations":list(repaired_paths.values())}
                eligible.append(("ARCHIVAL_PRE_ATLAS",w/"source"/f"lod{level}"))
        if actual["sha256"]!=expected["sha256"] and eligible and result["status"]=="MEASURED":
            # One predeclared choice by trial order, based on the independently
            # locked pre-atlas bytes, not on post-hoc visual or quality metrics.
            label,source=eligible[0]
            result["selected_trial"]=label
            from asset_factory.legacy_connected_atlas import evaluate
            opts=SimpleNamespace(**vars(args),layout="connected",persist=False,bake_all=False,bake_lod0=False,
                normal_lod0=False,normal_diagnose=False,normal_winding=False,normal_index=False,
                normal_index_qualify=False,normal_proxy=False,normal_runtime=False,normal_sidecar=False,normal_all=False)
            candidate=loc/"recovered-native";candidate.mkdir()
            native=evaluate(opts,source,candidate,level,production_recovery=archival)
            result["native_recovery"]=native
            require(native["status"]=="PASS" and native["structural"]["source_sha256"]==target,
                    "recovered native gates or pre-atlas identity failed")
            file=candidate/"editor"/"asset.glb"
            require(native["standalone_glb_sha256"]==expected["sha256"]==digest(file)
                    and file.stat().st_size==expected["bytes"],"final locked GLB identity not reproduced")
            qa,parts=inspect_review_glb(file.read_bytes(),budget)
            require(qa["triangles"]==expected["triangles"] and len(parts["transforms"])==expected["components"]
                    and sorted({k[1] for k in parts["parts"]})==expected["materials"],"recovered inventory drift")
            verify_articulation(locked_motion["corners"],articulation(parts))
            verify_compatibility_profile(file.parent/"asset.glb.import")
            recovered=file
            result["recovery"]="EXACT_MATCH"
            result["recovered_sha256"]=digest(file)
    except Exception as exc:
        result["error"]=str(exc);result["status"]="INCONCLUSIVE"
    finally:
        (loc/"identity-trials.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
        print("APEX_IDENTITY_TRIALS "+json.dumps({"family":args.family,"level":level,"status":result["status"],
            "recovery":result["recovery"],"trials":[{k:v for k,v in t.items() if k not in ("raw_delta","repair_delta")} for t in result["trials"]],
            "error":result.get("error")},sort_keys=True),flush=True)
    return result,recovered
