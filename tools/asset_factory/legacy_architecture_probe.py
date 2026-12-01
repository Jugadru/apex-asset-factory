"""Compare native master, original GLB, repaired GLB and current stock targets."""
import json
from collections import Counter
from pathlib import Path
from asset_factory.build import HERE,digest,read_request
from asset_factory.validate_glb import inspect
from asset_factory.secure_run import run
from asset_factory.topology_feasibility import metrics,assess_target

SUM_FIELDS=("triangles","referenced_rows","position_groups","boundary_edges","boundary_rows",
            "duplicate_position_rows","protected_rows","free_rows","components","nonmanifold_edges",
            "winding_conflicts","duplicate_faces")

def aggregate(rows):
    if not rows:raise ValueError("empty topology")
    return {k:sum(row[k] for row in rows) for k in SUM_FIELDS}|{"surfaces_or_objects":len(rows)}

def glb_metrics(path,budget):
    _,doc,decoded=inspect(path,budget)
    rows=[]
    for m,mesh in enumerate(doc["meshes"]):
        for s,p in enumerate(mesh["primitives"]):
            pos=decoded[p["attributes"]["POSITION"]]
            ids=[v[0] for v in decoded[p["indices"]]]
            rows.append({"key":f"{m}:{s}",**metrics(pos,[tuple(ids[i:i+3]) for i in range(0,len(ids),3)])})
    return aggregate(rows)

def target_matrix(rows):
    counts=Counter();invalid=Counter();all_rows=[]
    for row in rows:
        ids=row["indices"]
        if len(ids)%3:raise ValueError("index length")
        m=metrics(row["positions"],[tuple(ids[i:i+3]) for i in range(0,len(ids),3)])
        for t in row["targets"]:
            result=assess_target(m,t["target"])
            counts[result]+=1
            if t["stock_bad"]:invalid[result]+=1
            all_rows.append({"key":row["key"],"target":t["target"],"stock_bad":t["stock_bad"],
                             "feasibility":result,**m})
    if not all_rows:raise ValueError("empty target matrix")
    return {"targets":sum(counts.values()),"classifications":dict(counts),
            "invalid_stock_by_class":dict(invalid),"surface_metrics":aggregate([metrics(r["positions"],[tuple(r["indices"][i:i+3]) for i in range(0,len(r["indices"]),3)]) for r in rows]),
            "outcomes":all_rows}

def investigate(args,root,lod):
    work=root/"architecture"
    work.mkdir()
    candidate=root/"candidate"
    req=candidate/"source/request.json"
    source=candidate/"source/staging/asset.glb"
    repaired=candidate/"pbr/repaired.glb"
    pbr=candidate/"pbr/staging/asset.glb"
    paths=(source,repaired,pbr)
    before=[digest(path) for path in paths]
    budget=read_request(req)["triangle_budget"]
    generator=HERE/("openwheel_detail_vehicle.py" if args.family=="2012" else "wheel_detail_vehicle.py")
    report=work/"master.json"
    log=run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
             "--python",str(HERE/"master_blender_probe.py"),"--","--generator",str(generator),
             "--request",str(req),"--lod",str(lod),"--output",str(report)],
             work,work/"master.log",180)
    if "APEX_MASTER_TOPOLOGY PASS" not in log:raise ValueError("missing native master receipt")
    master=json.loads(report.read_text())["objects"]
    original=glb_metrics(source,budget);repaired_stats=glb_metrics(repaired,budget)
    master_stats=aggregate([x["master"] for x in master])
    if len({master_stats["triangles"],original["triangles"],repaired_stats["triangles"]})!=1:
        raise ValueError("master/export/repair triangle drift")
    guard=root/"guard"
    receipt=json.loads((guard/"report.json").read_text())
    if receipt["source_sha256"]!=before[2]:
        raise ValueError("guard extraction source mismatch")
    matrix=target_matrix(json.loads((guard/"surfaces.json").read_text()))
    if matrix["targets"]!=receipt["attempted"]:
        raise ValueError("native target count mismatch")
    decimate=None
    if lod==0:
        decimate=aggregate([x["decimate_half"] for x in master])
        decimate["component_count_changed_objects"]=sum(x["master"]["components"]!=x["decimate_half"]["components"] for x in master)
        decimate["material_slots_changed_objects"]=sum(x["master"]["materials"]!=x["decimate_half"]["materials"] for x in master)
        decimate["bounds_changed_objects"]=sum(x["master"]["bounds"]!=x["decimate_half"]["bounds"] for x in master)
        decimate["uv0_zero"]=sum(x["decimate_half"]["uv0_zero"] or 0 for x in master)
        decimate["uv0_missing_objects"]=sum(x["decimate_half"]["uv0_zero"] is None for x in master)
    if [digest(path) for path in paths]!=before:raise ValueError("source modified")
    result={"status":"MEASURED","promotion":"BLOCKED","master":master_stats,"serialized_original":original,
            "serialized_repaired":repaired_stats,"native_target_feasibility":matrix,"blender_half_diagnostic":decimate,
            "source_hashes":before,"source_preserved":True,"visual":"NOT_RUN","uv2_atlas":"NOT_RUN",
            "meshoptimizer_native":"NOT_RUN","full_chain":"NOT_RUN","next_gen":"NOT_RUN"}
    if lod==0:
        try:
            from asset_factory.legacy_procedural_chain import investigate_chain
            result["procedural_chain"]=investigate_chain(args,work,req,generator,report)
        except Exception as exc:
            result["procedural_chain"]={"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
    (work/"report.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
