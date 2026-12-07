"""Build a review-only handoff manifest from exact, current, qualified GLBs.

No asset publication, no replacement of approved Next-Gen content, no game
runtime authority. UV0 materials remain the supported runtime path; external
experimental UV2 maps are deliberately not bound to these GLBs.
"""
import json
import math
import hashlib
import shutil
from asset_factory.build import HERE,digest,read_request
from asset_factory.legacy_authored_chain import require,marker,strict_log,EXPECTED_SWITCH
from asset_factory.connected_uv2_current_baking import select_sources
from asset_factory.connected_uv2_projection_parts import inventory,pair
from asset_factory.authored_mesh_contract import unpack,rows
from asset_factory.legacy_compat_chain import verify_compatibility_profile,HISTORICAL_PARAMS
from asset_factory.secure_run import run
from asset_factory.lod import DISTANCES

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

CORNERS=("L_F","R_F","L_R","R_R")
SPIN=("Wheel","Rim","Hub","Spokes","CenterNut","BrakeDisc")
SERVICE=("Wheel","Rim","Spokes","CenterNut")

def articulation(parts):
    result={}
    transforms=parts["transforms"]
    for corner in CORNERS:
        names=[p+"_"+corner for p in SPIN+("Caliper",)]
        require(all(n in transforms and n in parts["roots"] for n in names),"missing independent wheel components")
        wheel=transforms[names[0]]
        center=wheel["translation"]
        for name in names:
            t=transforms[name];q=t["rotation"]
            require(t["matrix"] is None and t["scale"]==[1,1,1] and not t["children"]
                    and t["translation"]==center,"wheel pivot or hierarchy mismatch: "+name)
            require(len(q)==4 and abs(sum(x*x for x in q)-1)<=1e-6,"wheel rotation")
            x,y,z,w=q
            axis=(2*(x*y-z*w),1-2*(x*x+z*z),2*(y*z+x*w))
            require(max(abs(a-b) for a,b in zip(axis,(1,0,0)))<=1e-6,"wheel axle mismatch: "+name)
        positions=[v for (name,_),p in parts["parts"].items() if name==names[0] for v in p["positions"]]
        radius=max(math.hypot(v[0],v[2]) for v in positions)
        require(math.isfinite(radius) and radius>0,"wheel radius")
        result[corner]={"pivot_m":center,"radius_m":radius,"spin":names[:-1],"caliper":names[-1],
            "steering":names if corner.endswith("_F") else [],"suspension":names,
            "pit_service":[p+"_"+corner for p in SERVICE],"local_spin_axis":[0,1,0]}
    return result

def verify_articulation(reference,actual):
    require(reference.keys()==actual.keys(),"wheel corner coverage")
    for key in reference:
        a,b=reference[key],actual[key]
        require(abs(a["radius_m"]-b["radius_m"])<=1e-6,"wheel radius drift")
        require({k:v for k,v in a.items() if k!="radius_m"}==
                {k:v for k,v in b.items() if k!="radius_m"},"wheel articulation drift")

def final_switch(args,w,entries):
    # Reuse the existing native authored switch fixture on the FINAL hashed
    # PBR GLBs, using the same profile that qualified the editor imports.
    loc=w/"production-switch";loc.mkdir()
    params=HISTORICAL_PARAMS|{"meshes/generate_lods":"false"}
    profile='[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[params]\n\n'
    profile+="".join(k+"="+v+"\n" for k,v in params.items())
    for e in entries:
        file=loc/f"lod{e['level']}.glb"
        shutil.copyfile(w/e["workspace_path"],file)
        require(digest(file)==e["sha256"],"final switch input hash")
        file.with_suffix(".glb.import").write_text(profile)
    shutil.copyfile(HERE/"legacy_authored_switch.gd",loc/"legacy_authored_switch.gd")
    (loc/"project.godot").write_text('[application]\nconfig/name="APEX production review"\n')
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(loc)],loc,loc/"import.log",120))
    for e in entries:
        file=loc/f"lod{e['level']}.glb"
        verify_compatibility_profile(file.with_suffix(".glb.import"))
        require(digest(file)==e["sha256"],"final switch GLB mutation")
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(loc),"--script",
        "res://legacy_authored_switch.gd","--",*map(str,[e["triangles"] for e in entries])],
        loc,loc/"switch.log",90)),"APEX_LOD ")
    require(receipt=={"status":"PASS","distances_m":DISTANCES,"levels":EXPECTED_SWITCH,"visible_roots":1},
            "final authored LOD switch mismatch")
    return receipt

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
    entries=[];reference_parts=None;reference_articulation=None
    for level,editor,n,sha in select_sources(args,w,levels,pairs):
        source=editor/"asset.glb"
        receipt=baking["levels"][level]
        require(sha==receipt["source_sha256"] and n==receipt["triangles"],"baking source identity drift")
        require(source.is_file() and not source.is_symlink(),"regular review GLB required")
        qa,parts=inspect_review_glb(source.read_bytes(),budget)
        require(qa["sha256"]==sha and qa["triangles"]==n and digest(source)==sha,"review GLB identity drift")
        verify_compatibility_profile(editor/"asset.glb.import")
        motion=articulation(parts)
        if reference_parts is None:
            reference_parts=parts;reference_articulation=motion
        else:
            pair(reference_parts,parts)
            verify_articulation(reference_articulation,motion)
        entries.append({"level":level,"workspace_path":source.relative_to(w).as_posix(),
            "sha256":sha,"triangles":n,"bytes":source.stat().st_size,
            "components":len(parts["transforms"]),"materials":sorted({k[1] for k in parts["parts"]}),
            "material_route":"EMBEDDED_UV0","status":"REVIEW_CANDIDATE"})
    require(len(entries)==3,"incomplete review inventory")
    switch=final_switch(args,w,entries)
    result={"schema":1,"family":args.family,"candidate_sha":args.candidate_sha,
            "status":"PASS","scope":"hash-linked review inventory only","levels":entries,
            "geometry":"PASS","self_baking":"PASS","scalar_correspondence":"PASS",
            "asset_approval":"NOT_RUN","game_fast":"NOT_RUN","physical_gpu":"NOT_RUN",
            "articulation_static":{"status":"PASS","corners":reference_articulation},
            "articulation_motion":"NOT_RUN","lod_switch":switch,"runtime_uv2_maps":"NOT_BOUND","publication":"BLOCKED","promotion":"BLOCKED"}
    (w/"production-review.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("APEX_PRODUCTION_REVIEW "+json.dumps(result,sort_keys=True),flush=True)
    return result
