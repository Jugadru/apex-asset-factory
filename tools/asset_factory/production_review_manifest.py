"""Build a review-only handoff manifest from exact, current, qualified GLBs.

No asset publication, no replacement of approved Next-Gen content, no game
runtime authority. UV0 materials remain the supported runtime path; external
experimental UV2 maps are deliberately not bound to these GLBs.
"""
import json
from pathlib import Path
from asset_factory.build import HERE,digest,read_request
from asset_factory.legacy_authored_chain import require
from asset_factory.connected_uv2_current_baking import select_sources
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.validate_glb import inspect

def validate_levels(rows):
    require([r["level"] for r in rows]==[0,1,2],"three ordered review LODs required")
    counts=[r["triangles"] for r in rows]
    require(all(type(v) is int and v>0 for v in counts) and counts[0]>counts[1]>counts[2],
            "invalid LOD triangle ladder")
    require(counts[1]<=.90*counts[0] and counts[2]<=.75*counts[0],"LOD reduction budget")
    require(all(r["status"]=="PASS" and r["normal"]["status"]=="PASS" and
                r["fidelity_gate"]["status"]=="PASS" and r["channels"]["status"]=="PASS"
                for r in rows),"self bake prerequisites")

def validate_material_uv0(doc):
    # Explicitly identify the actual embedded material texture route.
    # The secondary atlas does not imply that its baked maps are bound.
    def check(info):
        require(info.get("texCoord",0)==0 and
                info.get("extensions",{}).get("KHR_texture_transform",{}).get("texCoord",0)==0,
                "material texture does not use UV0")
    for m in doc["materials"]:
        p=m.get("pbrMetallicRoughness",{})
        for k in ("baseColorTexture","metallicRoughnessTexture"):
            if k in p:check(p[k])
        for k in ("normalTexture","occlusionTexture","emissiveTexture"):
            if k in m:check(m[k])
        require("normalTexture" in m,"missing embedded normal texture")

def build_manifest(args,w,levels,pairs,quality,baking,detail):
    require(quality["status"]=="PASS" and baking["status"]=="PASS" and detail["status"]=="PASS",
            "review requires current geometry and baking gates")
    validate_levels(baking["levels"])
    require([r["level"] for r in detail["ao"]]==[0,1,2] and all(r["status"]=="PASS" for r in detail["ao"]),
            "AO qualification incomplete")
    require([r["level"] for r in detail["transfers"]]==[1,2] and
            all(r["status"]=="PASS" and r["unresolved_texels"]==0 and r["repeat"]=="PASS"
                for r in detail["transfers"]),"scalar correspondence incomplete")
    budget=read_request(HERE/("demo_wheel_"+args.family+".json"))["triangle_budget"]
    entries=[];inventory=None
    for level,editor,n,sha in select_sources(args,w,levels,pairs):
        source=editor/"asset.glb"
        receipt=baking["levels"][level]
        require(sha==receipt["source_sha256"] and n==receipt["triangles"],"baking source identity drift")
        qa,doc,_=inspect(source,budget,allow_uv2=True)
        require(qa["sha256"]==sha and qa["triangles"]==n and digest(source)==sha,"review GLB identity drift")
        validate_material_uv0(doc)
        parts=load(source)
        if inventory is None:inventory=parts
        else:pair(inventory,parts)
        entries.append({"level":level,"workspace_path":source.relative_to(w).as_posix(),
            "sha256":sha,"triangles":n,"bytes":source.stat().st_size,
            "components":len(parts["transforms"]),"materials":sorted({k[1] for k in parts["parts"]}),
            "material_route":"EMBEDDED_UV0","status":"REVIEW_CANDIDATE"})
    require(len(entries)==3,"incomplete review inventory")
    result={"schema":1,"family":args.family,"candidate_sha":args.candidate_sha,
            "status":"PASS","scope":"hash-linked review inventory only","levels":entries,
            "geometry":"PASS","self_baking":"PASS","scalar_correspondence":"PASS",
            "asset_approval":"NOT_RUN","game_fast":"NOT_RUN","physical_gpu":"NOT_RUN",
            "runtime_uv2_maps":"NOT_BOUND","publication":"BLOCKED","promotion":"BLOCKED"}
    (w/"production-review.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("APEX_PRODUCTION_REVIEW "+json.dumps(result,sort_keys=True),flush=True)
    return result
