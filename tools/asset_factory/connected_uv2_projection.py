"""Run the analytic projection fixture twice with a bounded native executor."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("workspace","candidate-sha","blender"):p.add_argument("--"+key,required=True)
    args=p.parse_args()
    require(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==args.candidate_sha,"checkout drift")
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/trial
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_projection_blender.py"),
            "--",str(out)],w,w/(trial+".log"),220))
        r=marker(log,"APEX_PROJECTION_FIXTURE ")
        require(r==json.loads((out/"receipt.json").read_text()),"projection receipt mismatch")
        require(r["status"]=="PASS" and set(r["fixtures"])=={"flat","positive","negative","partial"},"projection fixture coverage")
        for name,row in r["fixtures"].items():
            require(row["status"]=="PASS" and row["source_triangles"]==128 and row["target_triangles"]==2,"fixture geometry count")
            for kind in ("coverage","normal"):
                m=row[kind]
                if kind=="normal" and name=="partial":
                    require(m["status"]=="NOT_RUN","partial miss control drift")
                else:require(digest(out/name/(kind+".png"))==m["png_sha256"],"projection PNG hash")
        receipts.append(r)
    require(receipts[0]==receipts[1],"projection A/A mismatch")
    print("APEX_PROJECTION_CHAIN "+json.dumps(receipts[0]|{"repeat":"PASS","candidate_sha":args.candidate_sha},sort_keys=True),flush=True)
    return 0
if __name__=="__main__":sys.exit(main())
