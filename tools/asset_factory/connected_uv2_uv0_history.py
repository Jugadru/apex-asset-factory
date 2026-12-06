"""Exact UV0 byte provenance and bounded historical reconstruction.

Never substitute a new expected hash. Only observed float32 values at the
same byte offsets in matching GLB layouts are eligible. A candidate must
match the pre-existing historical SHA-256 exactly.
"""
import hashlib
import itertools
import json
import struct
from pathlib import Path
from asset_factory.validate_glb import inspect,read_document
from asset_factory.legacy_authored_chain import require,strict_log
from asset_factory.secure_run import run
from asset_factory.build import HERE,digest

MAX_VARIABLE_WORDS=16
MAX_COMBINATIONS=65536

def uv_offsets(path,budget):
    _,doc,_=inspect(path,budget)
    raw=path.read_bytes()
    n=struct.unpack_from("<I",raw,12)[0]
    start=28+n
    mapping={}
    for node in doc["nodes"]:
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            a=doc["accessors"][prim["attributes"]["TEXCOORD_0"]]
            v=doc["bufferViews"][a["bufferView"]]
            require(a["componentType"]==5126 and a["type"]=="VEC2","UV0 float32 accessor")
            base=start+v.get("byteOffset",0)+a.get("byteOffset",0)
            for i in range(a["count"]):
                for axis in range(2):
                    off=base+i*v.get("byteStride",8)+axis*4
                    key=(node["name"],prim["material"],i,axis)
                    require(off not in mapping,"shared UV offset")
                    mapping[off]=key
    return raw,mapping

def grouped_choices(items,choices,mapping,method):
    """Construct whole observed UV subvectors; do not split correlated copies."""
    groups={}
    for off,values in choices:
        if method=="component":
            key=mapping[off][0]
        elif method=="correlation":
            # Partition by which actual export labels share the same value.
            # Equality partitions ignore the numerical direction of the change.
            key=tuple(sorted(tuple(i for i,(_,_,raw,_) in enumerate(items)
                              if raw[off:off+4]==v) for v in values))
        elif method=="component_correlation":
            key=(mapping[off][0],tuple(sorted(tuple(i for i,(_,_,raw,_) in enumerate(items)
                              if raw[off:off+4]==v) for v in values)))
        else:raise ValueError("unknown grouping")
        groups.setdefault(key,[]).append(off)
    return [(offsets,sorted({tuple(raw[o:o+4] for o in offsets) for _,_,raw,_ in items}))
            for offsets in groups.values()]

def recover(paths,budget,expected,out):
    # Partition by exact byte layout after zeroing only UV0 float words.
    groups={}
    for label,path in paths.items():
        raw,mapping=uv_offsets(path,budget)
        masked=bytearray(raw)
        for i in mapping:masked[i:i+4]=b"\0"*4
        groups.setdefault(hashlib.sha256(masked).hexdigest(),[]).append((label,path,raw,mapping))
    rows=[];matches=[]
    for fingerprint,items in sorted(groups.items()):
        name,path,raw,mapping=items[0]
        if any(m!=mapping for _,_,_,m in items):
            rows.append({"layout":fingerprint,"status":"OFFSET_MAP_DRIFT"});continue
        choices=[];detail=[]
        for i,k in sorted(mapping.items()):
            variants={}
            for label,_,data,_ in items:variants.setdefault(data[i:i+4],[]).append(label)
            if len(variants)>1:
                choices.append((i,sorted(variants)))
                detail.append({"offset":i,"corner":k,"variants":[{"bits":v.hex(),
                    "value":struct.unpack("<f",v)[0],"observed_in":labels} for v,labels in sorted(variants.items())]})
        total=1
        for _,v in choices:total*=len(v)
        row={"layout":fingerprint,"sources":[x[0] for x in items],"variable_words":detail,
             "combinations":total,"attempted":0,"status":"NO_MATCH"}
        strategies=[(m,grouped_choices(items,choices,mapping,m)) for m in
                    ("component","correlation","component_correlation")]
        if len(choices)<=MAX_VARIABLE_WORDS and total<=MAX_COMBINATIONS:
            strategies.append(("independent",[([o],[(v,) for v in vs]) for o,vs in choices]))
        row["strategies"]=[]
        # Keep the original hard bound on actual hashing work per layout.
        # Search whole observed component variants before finer correlation.
        for method,blocks in strategies:
            combinations=1
            for _,vs in blocks:combinations*=len(vs)
            trial={"method":method,"blocks":len(blocks),"combinations":combinations,
                   "attempted":0,"status":"NO_MATCH"}
            row["strategies"].append(trial)
            if len(blocks)>MAX_VARIABLE_WORDS or combinations>MAX_COMBINATIONS-row["attempted"]:
                trial["status"]="BOUNDED_SKIP";continue
            for vals in itertools.product(*(v for _,v in blocks)):
                data=bytearray(raw)
                for (offsets,_),vector in zip(blocks,vals):
                    for i,val in zip(offsets,vector):data[i:i+4]=val
                row["attempted"]+=1;trial["attempted"]+=1
                if hashlib.sha256(data).hexdigest()!=expected:continue
                require(not out.exists(),"historical recovery destination exists")
                out.write_bytes(data)
                qa,_,_=inspect(out,budget)
                require(qa["sha256"]==expected and digest(out)==expected,"historical hash recovery mismatch")
                row["status"]=trial["status"]="EXACT_HISTORICAL_MATCH"
                row["selected"]=[{"offset":i,"bits":data[i:i+4].hex()} for i,_ in choices]
                matches.append(str(out.name));break
            if matches:break
        if not row["attempted"]:row["status"]="BOUNDED_SKIP"
        rows.append(row)
        if matches:break
    return {"status":"PASS" if matches else "NOT_RECOVERED","expected_sha256":expected,
            "groups":rows,"recovered_copy":matches[0] if matches else None}

def investigate(args,work,request,budget,original,observed,expected):
    sub=work/"uv0-stage";sub.mkdir()
    paths={"original":original,**observed}
    snapshots={}
    for mode in ("none","scaled_box","post_bevel","both","pre_export"):
        for threads in ("default","serial"):
            name=mode+"-"+threads
            out=sub/(name+".glb")
            flags=[] if threads=="default" else ["--threads","1"]
            strict_log(run([args.blender,"--background","--factory-startup",*flags,
                "--python-exit-code","1","--python",str(HERE/"connected_uv2_uv0_stage_probe_blender.py"),
                "--",str(request),str(out),mode],sub,sub/(name+".log"),180))
            paths[name]=out
            snapshots[name]=json.loads(out.with_suffix(".json").read_text())
    stage_deltas={}
    for mode in ("scaled_box","post_bevel","both","pre_export"):
        a,b=(snapshots[mode+"-"+t] for t in ("default","serial"))
        stage_deltas[mode]=[{"component":k,"phase":phase,"a":a.get(k,{}).get(phase),
             "b":b.get(k,{}).get(phase)} for k in sorted(set(a)|set(b))
             for phase in sorted(set(a.get(k,{}))|set(b.get(k,{})))
             if a.get(k,{}).get(phase)!=b.get(k,{}).get(phase)]
    # Minimal cache-only intervention: two independently launched processes
    # for each thread setting. Never use the results as a substitute baseline.
    cache_modes={}
    for mode in ("warm_triangles","warm_normals","warm_both"):
        exports={}
        for threads in ("default","serial"):
            for trial in ("a","b"):
                name=mode+"-"+threads+"-"+trial
                out=sub/(name+".glb")
                flags=[] if threads=="default" else ["--threads","1"]
                strict_log(run([args.blender,"--background","--factory-startup",*flags,
                    "--python-exit-code","1","--python",str(HERE/"connected_uv2_uv0_stage_probe_blender.py"),
                    "--",str(request),str(out),mode],sub,sub/(name+".log"),180))
                paths[name]=out;exports[threads+"-"+trial]=digest(out)
        cache_modes[mode]={"hashes":exports,"repeat_exact":len(set(exports.values()))==1,
                           "historical_exact":all(v==expected for v in exports.values())}
    before={k:digest(v) for k,v in paths.items()}
    recovery=recover(paths,budget,expected,sub/"historical-exact.glb")
    require(before=={k:digest(v) for k,v in paths.items()},"UV probe mutated observed assets")
    result={"status":"MEASURED","hashes":before,"stage_deltas":stage_deltas,
            "historical_recovery":recovery,"cache_interventions":cache_modes,"promotion":"BLOCKED"}
    (sub/"receipt.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_UV0_STAGE_PROBE "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return result
