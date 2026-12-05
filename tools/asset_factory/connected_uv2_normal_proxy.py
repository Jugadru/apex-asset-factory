"""Keep bake-proxy geometry out of production; audit the texture only."""
import json
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

def probe(args,w,source,baseline_dir,index_dir,proof):
    require(proof["status"]=="PASS" and digest(source)==proof["source_sha256"],"causal proof mismatch")
    w.mkdir()
    baseline=baseline_dir/"a"/"normal-self.png"
    receipt=baseline_dir/"a"/"receipt.json"
    proxy=index_dir/"candidate"/"a"/"normal-self.png"
    require(digest(proxy)==proof["candidate_normal_png_sha256"],"proxy PNG provenance")
    receipts=[]
    for trial in ("a","b"):
        out=w/(trial+".json")
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
            "--python-exit-code","1","--python",str(HERE/"connected_uv2_proxy_blender.py"),
            "--",str(source),str(baseline),str(proxy),str(receipt),str(out)],w,w/(trial+".log"),180))
        r=marker(log,"APEX_BAKE_PROXY ")
        require(r==json.loads(out.read_text()),"proxy receipt mismatch")
        receipts.append(r)
    require(receipts[0]==receipts[1],"proxy diagnostic A/A drift")
    require(digest(source)==proof["source_sha256"] and digest(proxy)==proof["candidate_normal_png_sha256"],"proxy audit mutated input")
    return receipts[0]|{"repeat":"PASS","proxy_geometry_for_runtime":False}
