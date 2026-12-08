"""Second-stage cross-LOD texel and native AO qualification."""
import json
import time
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run
from asset_factory.connected_uv2_current_baking import select_sources

def native(args,loc,script,argv,tag):
    loc.mkdir()
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
        "--python-exit-code","1","--python",str(HERE/script),"--",*map(str,argv),str(loc/"output")],
        loc,loc/"native.log",220))
    rec=marker(log,tag)
    require(rec==json.loads((loc/"output"/"receipt.json").read_text()),"native output receipt mismatch")
    return rec

def ao(args,loc,source,triangles,sha):
    loc.mkdir();receipts=[];elapsed=[]
    for trial in ("a","b"):
        out=loc/trial
        start=time.monotonic()
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_current_ao_blender.py"),
            "--",str(source),str(out),str(triangles)],loc,loc/(trial+".log"),220))
        elapsed.append(round(time.monotonic()-start,3))
        r=marker(log,"APEX_CURRENT_AO ")
        require(r==json.loads((out/"receipt.json").read_text()) and r["status"]=="PASS" and
                r["source_sha256"]==sha and r["triangles"]==triangles and r["missing_interior"]==0 and
                r["resolution"]==2048 and digest(out/"ao.png")==r["png_sha256"],"AO receipt")
        receipts.append(r)
    require(receipts[0]==receipts[1] and digest(source)==sha,"AO A/A or provenance drift")
    return receipts[0]|{"repeat":"PASS","elapsed_seconds":elapsed}

def transfer(args,loc,source,target,source_maps,source_ao,hashes):
    loc.mkdir()
    records=[];elapsed=[]
    for trial in ("a","b"):
        work=loc/trial
        start=time.monotonic()
        r=native(args,work,"connected_uv2_cross_lod_texels_blender.py",
                 (source,target,source_maps,source_ao),"APEX_CROSS_LOD_TEXELS ")
        elapsed.append(round(time.monotonic()-start,3))
        require(r["source_target_hashes"]==hashes and r["resolution"]==2048,"transfer provenance")
        require(set(r["channels"])=={"albedo","roughness","metallic","ao"},"transfer channel coverage")
        require(digest(work/"output"/"projection-coverage.png")==r["coverage_diagnostic"]["sha256"],"projection coverage diagnostic hash")
        for c,v in r["channels"].items():
            require(digest(work/"output"/(c+".png"))==v["sha256"],"transfer map hash")
        require(0<r["interior_texels"]<=r["texels"]<=2048**2 and
                r["mapped_texels"]+r["unresolved_texels"]==r["texels"],"transfer texel accounting")
        passed=r["unresolved_texels"]==r["unresolved_interior"]==0 and all(v["unresolved_source_samples"]==0 for v in r["channels"].values())
        require(r["status"]==("PASS" if passed else "FAIL"),"cross-LOD acceptance accounting")
        records.append(r)
    require(records[0]==records[1],"cross-LOD map A/A mismatch")
    return records[0]|{"repeat":"PASS","elapsed_seconds":elapsed,
                       "texels_per_second":[round(records[0]["texels"]/max(t,.001)) for t in elapsed]}

def run_all(args,w,levels,pairs,baking):
    require(baking["status"]=="PASS" and baking["qualified_levels"]==3,"requires qualified self baking")
    sources={i:(editor/"asset.glb",n,sha) for i,editor,n,sha in select_sources(args,w,levels,pairs)}
    root=w/"current-detail-transfer";root.mkdir()
    rows=[];transfers=[]
    def attempt(fn,loc):
        try:return fn()
        except Exception as exc:
            logs=sorted(loc.rglob("*.log"),key=lambda p:p.stat().st_mtime)
            return {"status":"FAIL","error":str(exc),"last_log":str(logs[-1].relative_to(loc)) if logs else None,
                    "tail":logs[-1].read_text(errors="replace")[-6000:] if logs else None}
    for level,(source,triangles,sha) in sorted(sources.items()):
        loc=root/f"ao-lod{level}"
        row=attempt(lambda:ao(args,loc,source,triangles,sha),loc)|{"level":level}
        rows.append(row)
        print("APEX_CURRENT_AO_LEVEL "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    if rows[0]["status"]=="PASS":
        source,_,sha=sources[0]
        maps=w/"current-baking/lod0/channels/a"
        source_ao=root/"ao-lod0/a/ao.png"
        for level in (1,2):
            target,_,target_sha=sources[level]
            loc=root/f"transfer-0-{level}"
            row=attempt(lambda:transfer(args,loc,source,target,maps,source_ao,[sha,target_sha]),loc)|{"level":level}
            transfers.append(row)
            print("APEX_CURRENT_DETAIL_PAIR "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    require(all(digest(source)==sha for source,_,sha in sources.values()),"qualified mesh mutated")
    result={"status":"PASS" if all(r["status"]=="PASS" for r in rows) and len(transfers)==2 and
            all(r["status"]=="PASS" for r in transfers) else "FAIL","ao":rows,"transfers":transfers,
            "scope":"AO and scalar/color cross-LOD all owned pixel centers; normal transfer, padding and runtime PBR still unqualified",
            "promotion":"BLOCKED"}
    (root/"receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
