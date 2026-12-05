"""Run two isolated native bakes on the exact previously gated atlas."""
import json
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

CHANNELS={"coverage","albedo","roughness","metallic"}

def verify_pair(a,b,sha,triangles):
    require(a==b,"native baking A/A mismatch")
    require(a.get("status")=="PASS" and a.get("source_sha256")==sha
            and a.get("triangles")==triangles and a.get("resolution")==2048,
            "bake provenance drift")
    channels=a.get("channels",{})
    require(set(channels)==CHANNELS,"incomplete baking channels")
    require(channels["coverage"].get("missing_interior_pixels")==0
            and channels["coverage"].get("interior_pixels",0)>0,"incomplete coverage")
    for name,row in channels.items():
        require(row.get("png_bytes",0)>0 and len(row.get("png_sha256",""))==64
                and len(row.get("raw_sha256",""))==64,"invalid channel receipt "+name)
    return a

def bake_probe(args,w,source,triangles,sha):
    require(digest(source)==sha,"bake source mismatch")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/trial
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_bake_blender.py"),
            "--",str(source),str(out),str(triangles)],w,w/(trial+".log"),220))
        row=marker(log,"APEX_UV2_BAKE ")
        require(row==json.loads((out/"receipt.json").read_text()),"native receipt mismatch")
        for name in CHANNELS:
            require(digest(out/(name+".png"))==row["channels"][name]["png_sha256"],"PNG hash mismatch")
        receipts.append(row)
    require(digest(source)==sha,"bake source mutated")
    return verify_pair(*receipts,sha,triangles)|{"repeat":"PASS"}
