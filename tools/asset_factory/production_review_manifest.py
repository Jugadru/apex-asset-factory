"""Build a review-only handoff manifest from exact, current, qualified GLBs.

No asset publication, no replacement of approved Next-Gen content, no game
runtime authority. UV0 materials remain the supported runtime path; external
experimental UV2 maps are deliberately not bound to these GLBs.
"""
import json
import math
import hashlib
from asset_factory.build import HERE,digest,read_request
from asset_factory.legacy_authored_chain import require
from asset_factory.connected_uv2_current_baking import select_sources
from asset_factory.connected_uv2_projection_parts import inventory,pair
from asset_factory.authored_mesh_contract import unpack,rows
from asset_factory.legacy_compat_chain import verify_compatibility_profile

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

def inspect_review_glb(raw,budget):
    # The untextured validator intentionally rejects PBR images and VEC4
    # tangents. Read the FINAL bytes using the already qualified authored
    # GLB reader, without stripping fields or changing the asset.
    doc,buf=unpack(raw)
    require(set(doc)<={"asset","scene","scenes","nodes","meshes","materials",
        "buffers","bufferViews","accessors","images","textures","samplers"},
        "unsupported final GLB document fields")
    require(doc["asset"]["version"]=="2.0","GLB asset version")
    length=doc["buffers"][0]["byteLength"]
    require(type(length) is int and 0<length<=len(buf) and len(buf)-length<=3
            and not any(buf[length:]),"final GLB buffer length")
    buf=buf[:length]
    for view in doc["bufferViews"]:
        start=view.get("byteOffset",0);size=view["byteLength"]
        require(view["buffer"]==0 and type(start) is int and type(size) is int
                and start>=0 and size>0 and start+size<=length,"final GLB view bounds")
    for image in doc["images"]:
        i=image["bufferView"]
        require(type(i) is int and 0<=i<len(doc["bufferViews"]) and image["mimeType"]=="image/png",
                "embedded PNG binding")
        v=doc["bufferViews"][i];start=v.get("byteOffset",0)
        require(buf[start:start+8]==b"\x89PNG\r\n\x1a\n","embedded PNG signature")
    for tex in doc["textures"]:
        require(type(tex["source"]) is int and 0<=tex["source"]<len(doc["images"])
                and type(tex["sampler"]) is int and 0<=tex["sampler"]<len(doc["samplers"]),
                "embedded texture binding")
    validate_material_uv0(doc)
    for mat in doc["materials"]:
        pbr=mat["pbrMetallicRoughness"]
        for info in (pbr["baseColorTexture"],pbr["metallicRoughnessTexture"],mat["normalTexture"]):
            require(type(info["index"]) is int and 0<=info["index"]<len(doc["textures"]),"material texture binding")
    count=0
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            require(set(prim["attributes"])=={"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"}
                    and prim.get("mode",4)==4,"final attribute contract")
            attrs=prim["attributes"]
            data={k:rows(doc,buf,attrs[k],width) for k,width in
                (("POSITION",3),("NORMAL",3),("TANGENT",4),("TEXCOORD_0",2),("TEXCOORD_1",2))}
            n=len(data["POSITION"])
            require(all(len(v)==n and all(math.isfinite(x) for r in v for x in r) for v in data.values()),
                    "final vertex attributes")
            for normal,tangent in zip(data["NORMAL"],data["TANGENT"]):
                require(abs(math.hypot(*normal)-1)<=.005 and abs(math.hypot(*tangent[:3])-1)<=.005
                        and abs(sum(x*y for x,y in zip(normal,tangent[:3])))<=.005 and abs(tangent[3])==1,
                        "final tangent frame")
            ids=[r[0] for r in rows(doc,buf,prim["indices"],1)]
            require(len(ids)%3==0 and all(0<=i<n for i in ids),"final indices")
            count+=len(ids)//3
    require(0<count<=budget,"final triangle budget")
    parts=inventory(doc,buf)
    require(sum(len(p["faces"]) for p in parts["parts"].values())==count,"instanced triangle accounting")
    return {"sha256":hashlib.sha256(raw).hexdigest(),"triangles":count},parts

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
        require(source.is_file() and not source.is_symlink(),"regular review GLB required")
        qa,parts=inspect_review_glb(source.read_bytes(),budget)
        require(qa["sha256"]==sha and qa["triangles"]==n and digest(source)==sha,"review GLB identity drift")
        verify_compatibility_profile(editor/"asset.glb.import")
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
