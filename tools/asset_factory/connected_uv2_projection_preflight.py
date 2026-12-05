"""Repeat the piece-local projection correspondence preflight on qualified GLBs."""
import json
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

def measure(args,w,source,target,source_sha,target_sha,source_triangles,target_triangles):
    require(digest(source)==source_sha and digest(target)==target_sha,"projection input provenance")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/(trial+".json")
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_projection_preflight_blender.py"),
            "--",str(source),str(target),str(out)],w,w/(trial+".log"),180))
        r=json.loads(out.read_text())
        require(marker(log,"APEX_PROJECTION_PREFLIGHT ")=={k:v for k,v in r.items() if k!="components"},"preflight receipt mismatch")
        require(r["status"]=="MEASURED" and r["source_sha256"]==source_sha and r["target_sha256"]==target_sha
                and r["source_triangles"]==source_triangles and r["target_triangles"]==target_triangles
                and r["samples"]==4*target_triangles and r["parts"]==len(r["components"])>0,"preflight coverage/provenance")
        receipts.append(r)
    require(receipts[0]==receipts[1],"projection preflight A/A mismatch")
    require(digest(source)==source_sha and digest(target)==target_sha,"projection source mutation")
    r=receipts[0]
    (w/"receipt.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    return {k:v for k,v in r.items() if k!="components"}|{"repeat":"PASS",
        "worst_parts":sorted(r["components"],key=lambda x:(-x["misses"],x["component"],x["material"]))[:5]}
