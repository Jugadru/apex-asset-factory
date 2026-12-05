"""Repeat self normal bakes; qualify coverage and provenance, not angular fidelity."""
import json
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

FILES={"coverage":"coverage","flat":"normal-flat","normal":"normal-self"}

def verify_normal_pair(a,b,sha,triangles):
    require(a==b,"normal bake A/A mismatch")
    require(a.get("status")=="PASS" and a.get("source_sha256")==sha
            and a.get("triangles")==triangles and a.get("resolution")==2048,"normal provenance drift")
    require(bool(a.get("source_uv")) and bool(a.get("target_uv")) and a["source_uv"]!=a["target_uv"],"normal UV route")
    count=a["coverage"]["interior_pixels"]
    require(count>0 and a["coverage"]["missing_interior_pixels"]==0,"normal coverage")
    for key in FILES:
        row=a[key]
        require(row["interior_pixels"]==count and row["png_bytes"]>0 and len(row["png_sha256"])==64
                and len(row["raw_sha256"])==64,"normal output receipt")
    require(a["flat"]["interior_sha256"]!=a["normal"]["interior_sha256"],"flat detail control")
    return a

def normal_probe(args,w,source,triangles,sha,diagnose=False,winding=False):
    require(digest(source)==sha,"normal source mismatch")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/trial
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_normal_blender.py"),
            "--",str(source),str(out),str(triangles),*(["--winding-probe"] if winding else ["--diagnose"] if diagnose else [])],w,w/(trial+".log"),220))
        row=marker(log,"APEX_UV2_NORMAL ")
        require(row==json.loads((out/"receipt.json").read_text()),"normal receipt mismatch")
        for key,name in FILES.items():
            require(digest(out/(name+".png"))==row[key]["png_sha256"],"normal PNG hash mismatch")
        if diagnose or winding:
            audit=row["normal"]["hemisphere_audit"]
            require(audit["negative_z_pixels"]==row["normal"]["negative_z_pixels"],"hemisphere count drift")
            require(len(audit["records"])==min(audit["negative_z_pixels"],64),"incomplete localization")
            require(audit["status"]==("PASS" if audit["negative_z_pixels"]==0 else "FAIL"),"invalid hemisphere status")
        if winding:
            proof=row["winding_probe"]
            require(proof["status"] in ("PASS","FAIL","INCONCLUSIVE","NOT_NEEDED"),"winding status")
            for key,item in proof.get("outcomes",{}).items():
                require(digest(out/key/"normal-self.png")==item["normal"]["png_sha256"],"proxy output hash mismatch")
        receipts.append(row)
    require(digest(source)==sha,"normal source changed")
    return verify_normal_pair(*receipts,sha,triangles)|{"repeat":"PASS"}
