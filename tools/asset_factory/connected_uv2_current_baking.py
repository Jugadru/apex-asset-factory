"""All-level UV0 to UV2 baking on the current qualified meshes.

No archival identity gate; all sources must be the exact same-run qualified
GLBs. Channel transfer, normal transfer and runtime checks are independent,
so a failed level/channel never prevents collection of the other results.
This is not yet a cross-LOD high-to-low texel projection implementation.
"""
import json
import math
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require
from asset_factory.connected_uv2_bake import bake_probe
from asset_factory.connected_uv2_bake_fidelity import measure
from asset_factory.connected_uv2_normal_all import evaluate

# Initial screen in RGB8 units for opaque, unshaded, base-mip two-view tests.
# Explicitly not a lit PBR or perceptual equivalence certification.
MAE_LIMIT=3.0
P95_LIMIT=12

def fidelity_gate(receipt):
    metrics=receipt.get("metrics",{})
    expected={f"v{v}-{c}" for v in range(2) for c in ("albedo","roughness","metallic")}
    failures=[]
    if receipt.get("status")!="MEASURED" or receipt.get("aa")!="PASS" or set(metrics)!=expected:
        failures.append("incomplete runtime fidelity receipt")
    for key,row in metrics.items():
        mae=row.get("mae_rgb8",float("inf"));p95=row.get("p95_max_rgb8",float("inf"))
        if not (math.isfinite(mae) and math.isfinite(p95) and 0<=mae<=MAE_LIMIT
                and 0<=p95<=P95_LIMIT and row.get("pixels",0)>0):
            failures.append(key)
    return {"status":"PASS" if not failures else "FAIL","failures":failures,
            "mae_limit_rgb8":MAE_LIMIT,"p95_max_limit_rgb8":P95_LIMIT}

def select_sources(args,w,levels,pairs):
    result=[]
    if args.family=="2012":
        copies=[(r["target_level"],c) for r in pairs for c in r["steering_vehicle_copies"]]
        require(sorted(c["level"] for _,c in copies)==[0,1,2],"corrected bake source coverage")
        for pair,c in copies:
            level=c["level"];editor=w/f"intelligent-0-{pair}"/f"vehicle-copy-lod{level}"/"editor"
            result.append((level,editor,c["splice"]["triangles"],c["candidate_sha256"]))
    else:
        for r in levels:
            result.append((r["level"],w/f"level{r['level']}"/"editor",r["triangles"],r["standalone_glb_sha256"]))
    for level,editor,triangles,sha in result:
        require(digest(editor/"asset.glb")==sha and triangles>0,"qualified baking source drift")
    return sorted(result)

def run_all(args,w,levels,pairs,quality):
    require(quality.get("status")=="PASS" and quality.get("baking_prerequisite")=="PASS",
            "baking requires current quality PASS")
    root=w/"current-baking";root.mkdir()
    rows=[]
    for level,editor,triangles,sha in select_sources(args,w,levels,pairs):
        loc=root/f"lod{level}";loc.mkdir()
        source=editor/"asset.glb"
        row={"level":level,"source_sha256":sha,"triangles":triangles,
             "status":"FAIL","channels":{"status":"NOT_RUN"},"fidelity":{"status":"NOT_RUN"},
             "fidelity_gate":{"status":"NOT_RUN"},"normal":{"status":"NOT_RUN"},
             "ao":"NOT_RUN","cross_lod_texels":"NOT_RUN"}
        def attempt(key,fn):
            try:row[key]=fn()
            except Exception as exc:
                logs=sorted(loc.rglob("*.log"),key=lambda p:p.stat().st_mtime)
                row[key]={"status":"FAIL","error":str(exc),
                          "last_log":str(logs[-1].relative_to(loc)) if logs else None,
                          "tail":logs[-1].read_text(errors="replace")[-4000:] if logs else None}
        attempt("channels",lambda:bake_probe(args,loc/"channels",source,triangles,sha))
        if row["channels"]["status"]=="PASS":
            attempt("fidelity",lambda:measure(args,editor,loc/"channels",sha))
            if row["fidelity"]["status"]=="MEASURED":
                row["fidelity_gate"]=fidelity_gate(row["fidelity"])
        attempt("normal",lambda:evaluate(args,loc/"normal",editor,source,triangles,sha))
        require(digest(source)==sha,"baking mutated qualified source")
        row["status"]="PASS" if all(row[k]["status"]=="PASS" for k in ("channels","fidelity_gate","normal")) else "FAIL"
        (loc/"receipt.json").write_text(json.dumps(row,indent=2,allow_nan=False))
        print("APEX_CURRENT_BAKE_LEVEL "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
        rows.append(row)
    result={"status":"PASS" if len(rows)==3 and all(r["status"]=="PASS" for r in rows) else "FAIL",
            "qualified_levels":sum(r["status"]=="PASS" for r in rows),"levels":rows,
            "scope":"all-level self UV0-to-UV2 channels and normal diagnostics; AO and cross-LOD texels not qualified",
            "promotion":"BLOCKED"}
    (root/"receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
