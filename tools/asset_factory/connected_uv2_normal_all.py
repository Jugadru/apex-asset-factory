"""All-LOD normal transfer gate: choose clean bake or qualified offline proxy."""
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require
from asset_factory.connected_uv2_normal import normal_probe
from asset_factory.connected_uv2_normal_index import index_probe
from asset_factory.connected_uv2_normal_proxy import probe
from asset_factory.connected_uv2_normal_sidecar import measure

def clean_receipts(baseline,sha,png_sha):
    require(baseline["status"]==baseline["repeat"]=="PASS" and baseline["source_sha256"]==sha,"clean normal provenance")
    normal=baseline["normal"]
    audit=normal["hemisphere_audit"]
    require(normal["negative_z_pixels"]==audit["negative_z_pixels"]==0
            and audit["status"]=="PASS" and not audit["records"]
            and not audit["examples_truncated"] and audit["unlocated"]==audit["ambiguous"]==0,
            "clean normal hemisphere gate")
    require(normal["png_sha256"]==png_sha,"clean PNG hash mismatch")
    require(baseline["coverage"]["missing_interior_pixels"]==0 and baseline["coverage"]["interior_pixels"]>0,"clean coverage")
    return ({"status":"NOT_NEEDED","source_sha256":sha,"baseline_negative_z_pixels":0,
             "candidate_negative_z_pixels":0,"promotion":"BLOCKED"},
            {"status":"NOT_NEEDED","negative_after":0,"repeat":"PASS","proxy_normal_png_sha256":png_sha,
             "runtime_mesh":"ORIGINAL_UNMODIFIED","proxy_geometry_for_runtime":False,"promotion":"BLOCKED"})

def evaluate(args,w,editor,source,triangles,sha):
    require(digest(source)==sha,"all-LOD original GLB hash")
    w.mkdir()
    baseline_dir=w/"baseline"
    index_dir=w/"index"
    baseline=normal_probe(args,baseline_dir,source,triangles,sha,True)
    count=baseline["normal"]["negative_z_pixels"]
    if count==0:
        proof,proxy=clean_receipts(baseline,sha,digest(baseline_dir/"a"/"normal-self.png"))
    else:
        proof=index_probe(args,index_dir,source,triangles,sha,baseline)
        require(proof["status"]=="PASS","all-LOD index-only causal gate")
        proxy=probe(args,w/"proxy",source,baseline_dir,index_dir,proof)
        require(proxy["status"]=="PASS" and proxy["negative_after"]==0,"all-LOD proxy oracle gate")
    result={"status":"FAIL","source_sha256":sha,"triangles":triangles,
            "baseline_negative_z_pixels":count,"selected_negative_z_pixels":proxy["negative_after"],
            "normal_self":baseline,"index_probe":proof,"normal_proxy":proxy,
            "promotion":"BLOCKED"}
    sidecar=measure(args,w/"sidecar",editor,baseline_dir,index_dir,proof,proxy,triangles)
    require(digest(source)==sha,"all-LOD original GLB mutated")
    require(sidecar["status"]=="MEASURED" and sidecar["geometry"]=="EXACT_ORIGINAL"
            and sidecar["calibration"]==sidecar["mask_and_flat"]==sidecar["repeat"]=="PASS",
            "all-LOD runtime diagnostic gate")
    result.update(status="PASS",normal_sidecar=sidecar)
    return result
