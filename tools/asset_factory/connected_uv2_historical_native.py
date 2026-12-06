"""Independent exact historical LOD1 qualification, without promotion or baking."""
import json
import shutil
from asset_factory.build import HERE,digest,read_request
from asset_factory.legacy_authored_chain import require,strict_log,marker
from asset_factory.secure_run import run
from asset_factory.connected_uv2_historical_uv0_lock import restore,HISTORICAL
from asset_factory.connected_uv2_steering_vehicle_copy import qualify
from asset_factory.connected_uv2_intelligent_projection import (
    STEERING_VEHICLE_BASELINE,VISUAL_LOCALIZATION_BASELINE,CROSS_LOD_BASELINE,
    EXTRA_HOLDOUT_BASELINE,receipt_differences)

# Actual original LOD1 receipt from CI 47522582859, job 145682010951.
ORIGINAL=json.loads('{"baking":"NOT_RUN","level":1,"native_blender":{"below_1_25px":0,"chart_gap_violations":0,"charts":1611,"degenerate":0,"min_altitude_px":1.3861888935238926,"min_area_px2":2.3974018171429634,"min_atlas_border_px":2.009999990463257,"min_chart_gap_lower_bound_px":4,"occupied_uv_fraction":0.547201820156783,"out_of_bounds":0,"overlap_pairs":0,"pair_checks":110062,"status":"PASS","subpixel_altitude_triangles":0,"triangles":6844,"uv0_max_abs_delta":2.9802322387695312e-8,"uv2_max_abs_delta":2.9802322387695312e-8,"v_flipped":true},"native_godot":{"below_1_25px":0,"chart_gap_violations":0,"charts":1611,"degenerate":0,"min_altitude_px":1.3861888935238926,"min_area_px2":2.397417842410505,"min_atlas_border_px":2.009999990463257,"min_chart_gap_lower_bound_px":4,"occupied_uv_fraction":0.5472018137426422,"out_of_bounds":0,"overlap_pairs":0,"pair_checks":110062,"status":"PASS","subpixel_altitude_triangles":0,"triangles":6844,"uv0_max_abs_delta":0,"uv2_max_abs_delta":0,"v_flipped":false},"native_mesh":{"base_uv0_degenerate":0,"lod_index_bytes":0,"lod_levels":0,"lod_triangles":0,"lod_uv0_degenerate":0,"mesh_buffer_bytes":780216,"triangles":6844,"vertices":20532},"persisted_atlas":"NOT_RUN","promotion":"BLOCKED","serialized_tangents":{"original_binary_prefix":"EXACT","parent_sha256":"2624b6fff48e12de1e81769ee872babed3fa886f47b39fb016d288d84dd55f46","promotion":"BLOCKED","reference_sha256":"5d9e5319c5c0afa9c86c7a000382d17201249be5ea4c15cdfdc708bdcf3a5bce","sha256":"c464e7a0a7f8d4ba82524d2ca85b2d1a88a55c89a62283c203c1558bba85eb9a","status":"STRUCTURAL_PASS","tangent_rows":10780},"standalone_glb_sha256":"f551f2b3b636c56d3258d336eb9c8ae6383a3bf6f74678107cbfd8a919a193c7","status":"PASS","structural":{"adaptive_cell_baseline":{"charts":3594,"grid":60,"min_altitude_px":1.264129638671875,"min_cell_margin_px":1.9999430338541515,"occupied_uv_fraction":0.2108523265836135,"shared_index_edges":3250,"subpixel_altitude_triangles":0,"vertex_rows":14032},"atlas_sha256":"5a86cf4fc988d75dca179320148617706261cce6acc1ae30cc81d04f7cf7a8f5","below_1_25px":0,"chart_count_reduced":true,"chart_gap_violations":0,"charts":1611,"coverage_improved":true,"degenerate":0,"layout":"connected","min_altitude_px":1.3861888935238926,"min_area_px2":2.397417842410505,"min_atlas_border_px":2.009999990463257,"min_chart_gap_lower_bound_px":4,"occupied_uv_fraction":0.5472018137426422,"out_of_bounds":0,"overlap_pairs":0,"pair_checks":110062,"plan_aa":"PASS","repair":{"native_triangles_retained":6030,"output_charts":1611,"packing_scale":1.0744209289550781,"stretch":"NOT_RUN","triangles_reparameterized":814},"source_sha256":"926f067821adaecbece5e4f4b31300f723b817a7b139fb95aa46b6a7abe7a92a","status":"PASS","subpixel_altitude_triangles":0,"triangles":6844},"triangles":6844,"visual":{"atlas_aa":{"changed_pixels":0,"height":540,"max_channel_delta":0,"pixel_count":518400,"pixel_identity":"PASS","png_sha256_equal":true,"rgba_sha256_a":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","rgba_sha256_b":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","width":960},"historical_aa":{"changed_pixels":0,"height":540,"max_channel_delta":0,"pixel_count":518400,"pixel_identity":"PASS","png_sha256_equal":true,"rgba_sha256_a":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","rgba_sha256_b":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","width":960},"historical_atlas":{"changed_pixels":0,"height":540,"max_channel_delta":0,"pixel_count":518400,"pixel_identity":"PASS","png_sha256_equal":true,"rgba_sha256_a":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","rgba_sha256_b":"e10f3b09fba2280ef1f1413230fafd9b78d6c6c46633ddd2f22538c2ed9cb6a1","width":960}}}')

def qualify_historical(args,w,rows):
    from asset_factory.legacy_connected_atlas import evaluate
    require(args.family=="2012" and not any(getattr(args,k,False) for k in
        ("bake_lod0","bake_all","normal_lod0","normal_all","normal_diagnose","normal_winding",
         "normal_index","normal_index_qualify","normal_proxy","normal_runtime","normal_sidecar")),
        "historical qualification is not baking")
    source=w/"source/lod1";original=source/"staging/asset.glb"
    budget=read_request(source/"request.json")["triangle_budget"]
    raw_sha=digest(original);request_sha=digest(source/"request.json")
    lab=w/"historical-native";lab.mkdir()
    recovered=lab/"reference";recovered.mkdir();(recovered/"staging").mkdir()
    shutil.copyfile(source/"request.json",recovered/"request.json")
    raw=recovered/"staging/asset.glb"
    recovery=restore(original,raw,budget)
    print("APEX_HISTORICAL_LOCK "+json.dumps(recovery,sort_keys=True),flush=True)
    reference=lab/"original-atlas";reference.mkdir()
    base=evaluate(args,source,reference,1,recovered_raw=raw)
    base_delta=receipt_differences(ORIGINAL,{k:base.get(k) for k in ORIGINAL})
    # Capture is independently regenerated through the complete historical atlas pipeline.
    corrected=lab/"corrected-atlas"
    component=w/"intelligent-0-1/a-raw.glb"
    result=qualify(args,raw,component,corrected,1,reference/"editor/editor-a.png")
    frozen=STEERING_VEHICLE_BASELINE["1"]
    corrected_delta=receipt_differences(frozen,{k:result[k] for k in frozen})
    visual_delta=receipt_differences(VISUAL_LOCALIZATION_BASELINE["1"],result["visual_localization"])
    new0=w/"intelligent-0-1/vehicle-copy-lod0/editor/asset.glb"
    new1=corrected/"editor/asset.glb"
    a=w/"level0/editor/asset.glb";b=reference/"editor/asset.glb"
    cross=lab/"cross.json"
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
        "--python-exit-code","1","--python",str(HERE/"connected_uv2_steering_cross_lod_blender.py"),
        "--",str(a),str(b),str(new0),str(new1),str(cross)],lab,lab/"cross.log",180))
    c=marker(log,"APEX_CORRECTED_CROSS_LOD ")
    require(c==json.loads(cross.read_text()) and c["status"]=="PASS","historical cross-LOD receipt")
    cross_delta=receipt_differences(CROSS_LOD_BASELINE["1"],c["groups"])
    extra=lab/"extra.json"
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
        "--python-exit-code","1","--python",str(HERE/"connected_uv2_specialized_extra_holdout_blender.py"),
        "--",str(new0),str(new1),str(extra)],lab,lab/"extra.log",180))
    e=marker(log,"APEX_SPECIALIZED_EXTRA_HOLDOUT ")
    require(e==json.loads(extra.read_text()) and e["hashes"]==[digest(new0),digest(new1)],"historical extra provenance")
    prior=EXTRA_HOLDOUT_BASELINE["2012"]["1"]
    extra_delta=receipt_differences({k:v for k,v in prior.items() if k!="hashes"},
                                   {k:v for k,v in e.items() if k!="hashes"})
    require(digest(original)==raw_sha and digest(source/"request.json")==request_sha and digest(raw)==HISTORICAL,
            "historical qualification mutated original")
    gates={"original_atlas":base["status"]=="PASS" and not base_delta,
           "corrected_atlas":result["status"]=="PASS" and not corrected_delta,
           "visual_localization":not visual_delta,"cross_lod":not cross_delta,
           "extra_holdout":e["status"]=="PASS" and not extra_delta}
    receipt={"status":"PASS" if all(gates.values()) else "FAIL","recovery":recovery,
        "gates":gates,"original_atlas_differences":base_delta,"corrected_atlas_differences":corrected_delta,
        "visual_differences":visual_delta,"cross_lod_differences":cross_delta,"extra_differences":extra_delta,
        "original_atlas_sha256":base.get("standalone_glb_sha256"),"corrected_atlas_sha256":result["candidate_sha256"],
        "original_visual_equivalence":result["original_visual_equivalence"],
        "cross_lod":c["groups"],"extra_holdout":{"samples":e["samples"],"unresolved":e["unresolved"]},
        "procedural_determinism":"NOT_QUALIFIED","promotion":"BLOCKED","baking":"NOT_RUN"}
    (lab/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False))
    print("APEX_HISTORICAL_NATIVE "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return receipt
