"""Measure all authored procedural master LODs before export; diagnostic only."""
import json
import math
from pathlib import Path
from asset_factory.build import HERE,digest
from asset_factory.secure_run import run


def indexed(rows):
    out={}
    for row in rows:
        name=row["name"]
        if not isinstance(name,str) or not name or name in out:
            raise ValueError("invalid or duplicate master object")
        m=row["master"]
        c=row["object_contract"]
        if type(m["triangles"]) is not int or m["triangles"]<=0:
            raise ValueError("invalid master triangle count")
        if len(c["matrix_world"])!=4 or any(len(r)!=4 or not all(math.isfinite(x) for x in r) for r in c["matrix_world"]):
            raise ValueError("invalid world transform")
        if len(c["world_bounds"])!=3 or any(len(r)!=2 or not all(math.isfinite(x) for x in r) or r[0]>r[1] for r in c["world_bounds"]):
            raise ValueError("invalid world bounds")
        if not isinstance(c["material_slots"],list):
            raise ValueError("invalid material slots")
        if m["uv0_zero"] is not None and (type(m["uv0_zero"]) is not int or not 0<=m["uv0_zero"]<=m["triangles"]):
            raise ValueError("invalid master UV count")
        out[name]=row
    if not out:
        raise ValueError("empty master")
    return out


def envelope(objects):
    b=[x["object_contract"]["world_bounds"] for x in objects.values()]
    return [[min(v[k][0] for v in b),max(v[k][1] for v in b)] for k in range(3)]


def max_delta(a,b):
    return max(abs(x-y) for ar,br in zip(a,b) for x,y in zip(ar,br))


def compare_chain(reports):
    if [x["lod"] for x in reports]!=[0,1,2]:
        raise ValueError("complete ordered master chain required")
    levels=[indexed(x["objects"]) for x in reports]
    base=levels[0]
    base_env=envelope(base)
    summary=[]
    for level,objects in enumerate(levels):
        names=set(objects)
        common=sorted(names & set(base))
        previous=levels[max(0,level-1)]
        prev_common=sorted(names & set(previous))
        uv=[x["master"]["uv0_zero"] for x in objects.values()]
        row={"lod":level,"objects":len(objects),"triangles":sum(x["master"]["triangles"] for x in objects.values()),
             "world_bounds":envelope(objects),"uv0_zero":sum(x for x in uv if x is not None),
             "uv0_missing_objects":sum(x is None for x in uv),
             "missing_names":sorted(set(base)-names),"extra_names":sorted(names-set(base)),
             "pivot_or_transform_drift":[n for n in common if objects[n]["object_contract"]["matrix_world"]!=base[n]["object_contract"]["matrix_world"]],
             "material_slots_drift":[n for n in common if objects[n]["object_contract"]["material_slots"]!=base[n]["object_contract"]["material_slots"]],
             "used_material_indices_drift":[n for n in common if objects[n]["master"]["materials"]!=base[n]["master"]["materials"]],
             "component_count_drift":[n for n in common if objects[n]["master"]["components"]!=base[n]["master"]["components"]],
             "object_triangle_increase":[n for n in prev_common if objects[n]["master"]["triangles"]>previous[n]["master"]["triangles"]],
             "max_object_bounds_delta_m":max((max_delta(objects[n]["object_contract"]["world_bounds"],base[n]["object_contract"]["world_bounds"]) for n in common),default=None)}
        row["envelope_delta_m"]=max_delta(row["world_bounds"],base_env)
        summary.append(row)
    return {"status":"MEASURED","promotion":"BLOCKED","levels":summary,
            "strictly_decreasing_total":all(a["triangles"]>b["triangles"] for a,b in zip(summary,summary[1:])),
            "scope":"three procedural masters before export; no render or promotion",
            "serialized_uv0":"NOT_RUN","uv2":"NOT_RUN","tangents":"NOT_RUN","visual":"NOT_RUN","calibrated_surface_error":"NOT_RUN"}


def investigate_chain(args,work,request,generator,master0):
    w=work/"procedural-chain"
    w.mkdir()
    initial=(digest(request),digest(generator),digest(master0))
    reports=[json.loads(master0.read_text())]
    for lod in (1,2):
        d=w/f"lod{lod}"
        d.mkdir()
        out=d/"master.json"
        log=run([args.blender,"--background","--factory-startup","--threads","1",
                 "--python-exit-code","1","--python",str(HERE/"master_blender_probe.py"),
                 "--","--generator",str(generator),"--request",str(request),"--lod",str(lod),"--output",str(out)],
                d,d/"master.log",180)
        if "APEX_MASTER_TOPOLOGY PASS" not in log or out.with_suffix(".glb").exists():
            raise ValueError("master chain probe missing receipt or exported unexpectedly")
        reports.append(json.loads(out.read_text()))
    result=compare_chain(reports)
    if initial!=(digest(request),digest(generator),digest(master0)):
        raise ValueError("original chain inputs changed")
    result["source_hashes"]=list(initial)
    result["source_preserved"]=True
    (w/"report.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
