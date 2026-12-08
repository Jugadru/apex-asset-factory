"""Repeat the piece-local projection correspondence preflight on qualified GLBs."""
import json
import subprocess
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run,LOG_LIMIT

def measure(args,w,source,target,source_sha,target_sha,source_triangles,target_triangles):
    require(digest(source)==source_sha and digest(target)==target_sha,"projection input provenance")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/(trial+".json")
        logfile=w/(trial+".log")
        try:
            log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
                "--python-exit-code","1","--python",str(HERE/"connected_uv2_projection_preflight_blender.py"),
                "--",str(source),str(target),str(out)],w,logfile,180))
            require(log.splitlines().count("APEX_PROJECTION_BVH_CONTROL PASS")==1,"native BVH control receipt missing")
        except (subprocess.SubprocessError,ValueError) as exc:
            # Keep bounded diagnostics visible even if Blender never wrote JSON.
            if logfile.is_file():
                with logfile.open("rb") as stream:
                    stream.seek(max(0,logfile.stat().st_size-min(LOG_LIMIT,16384)))
                    tail=stream.read(16384).decode("utf-8",errors="replace")
                print("APEX_PROJECTION_NATIVE_FAILURE "+json.dumps({"trial":trial,
                    "source_sha256":source_sha,"target_sha256":target_sha,"error":str(exc),
                    "log_tail":tail},sort_keys=True),flush=True)
            raise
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
