"""Controlled diagnostics; do not change the existing legacy promotion gate."""
import json
from pathlib import Path
import shutil
import subprocess

from asset_factory.build import HERE, digest, read_request
from asset_factory.validate_glb import inspect
from asset_factory.secure_run import run
from asset_factory.import_profile import precise_project

ROOT = HERE.parents[1]
FIELDS = ("triangles", "native_uv_degenerate", "double_uv_degenerate",
          "exact_uv_zero", "geometry_zero", "new_index_triplets")


def aggregate(rows):
    if not rows:
        raise ValueError("empty native surface receipt")
    base = {k:0 for k in FIELDS}
    lod = dict(base)
    levels = 0
    offenders = []
    for row in rows:
        for k in FIELDS:
            base[k] += row["base"][k]
        levels += len(row["lods"])
        for index, entry in enumerate(row["lods"]):
            for k in FIELDS:
                lod[k] += entry[k]
            if entry["native_uv_degenerate"]:
                offenders.append({"node":row["node"], "surface":row["surface"],
                                  "lod":index, "count":entry["native_uv_degenerate"],
                                  "examples":entry["examples"]})
    offenders.sort(key=lambda x:(-x["count"],x["node"],x["surface"],x["lod"]))
    return {"base":base, "generated":lod, "lod_levels":levels,
            "surface_count":len(rows), "top_offenders":offenders[:8]}


def native_error(returncode, stdout, stderr, markers):
    # Preserve actual first errors rather than letting shutdown warnings hide them.
    lines = (stdout + "\n" + stderr).splitlines()
    errors = [line for line in lines if "ERROR:" in line or "Assertion failed" in line]
    diagnostic = "\n".join(errors[:12])
    return (f"native probe failed: exit={returncode}, receipts={markers}; "
            + (diagnostic or "\n".join(lines[:20]))[:4000])


def audit(args, directory, mode, angle=None):
    shutil.copyfile(HERE/"lod_causal_probe.gd", directory/"lod_causal_probe.gd")
    p = subprocess.run([args.godot,"--headless","--path",str(directory),
                        "--script","res://lod_causal_probe.gd","--",mode] +
                       ([] if angle is None else [str(angle)]),
                       capture_output=True,text=True,timeout=120)
    (directory/"causal-probe.log").write_text(p.stdout+"\n"+p.stderr)
    rows = [line[len("APEX_LOD_CAUSAL "):] for line in p.stdout.splitlines()
            if line.startswith("APEX_LOD_CAUSAL ")]
    if p.returncode or "ERROR:" in p.stdout+p.stderr or len(rows)!=1:
        raise ValueError(native_error(p.returncode, p.stdout, p.stderr, len(rows)))
    report = json.loads(rows[0])
    if report["mode"] != mode:
        raise ValueError("native mode mismatch")
    result = aggregate(report["surfaces"])
    if angle is not None:
        result["normal_merge_angle"] = angle
    return result


def fresh_project(args, directory, glb, project, precise=False, editor_import=True):
    directory.mkdir()
    shutil.copyfile(glb,directory/"asset.glb")
    if digest(glb)!=digest(directory/"asset.glb"):
        raise ValueError("probe changed input")
    text = project.read_text()
    (directory/"project.godot").write_text(precise_project(text) if precise else text)
    if editor_import:
        log = run([args.godot,"--headless","--editor","--import","--path",str(directory)],
                  directory,directory/"import.log",120)
        if "ERROR:" in log:
            raise ValueError("diagnostic import failed")
    return directory


def attribute_delta(first, second, budget):
    _, a, x = inspect(first,budget)
    _, b, y = inspect(second,budget)
    if a != b:
        return {"same_document":False,"binary_equal":digest(first)==digest(second)}
    groups = {}
    for mesh in a["meshes"]:
        for p in mesh["primitives"]:
            for attr, index in list(p["attributes"].items())+[("INDICES",p["indices"])]:
                row = groups.setdefault(attr, {"changed_rows":0,"max_abs_delta":0.0})
                for aa,bb in zip(x[index],y[index]):
                    if aa!=bb:
                        row["changed_rows"]+=1
                        row["max_abs_delta"]=max(row["max_abs_delta"],max(abs(u-v) for u,v in zip(aa,bb)))
    return {"same_document":True,"binary_equal":digest(first)==digest(second),"attributes":groups}


def repeat_exports(args, root, candidate, lod):
    # Same generator, request and executable; independent fresh processes.
    root.mkdir()
    req = candidate/"source/request.json"
    budget = read_request(req)["triangle_budget"]
    generator = HERE/"openwheel_detail_vehicle.py"
    exports = {}
    for mode, extra in (("default",[]),("single",["--threads","1"])):
        for n in (1,2):
            w = root/(mode+str(n))
            w.mkdir()
            output=w/"asset.glb"
            run([args.blender,"--background","--factory-startup",*extra,"--python-exit-code","1",
                 "--python",str(generator),"--","--request",str(req),"--output",str(output),
                 "--derived-lod",str(lod)],w,w/"export.log",180)
            exports[mode+str(n)] = output
    return {a+"__"+b:attribute_delta(exports[a],exports[b],budget)
            for a,b in (("default1","default2"),("single1","single2"),("default1","single1"))}


def diagnose(args, root, lod):
    w=root/"causal"
    w.mkdir()
    candidate=root/"candidate"
    source=candidate/"source/staging"
    pbr=candidate/"pbr/staging"
    asset=pbr/"asset.glb"
    source_hash=digest(asset)
    results={"status":"MEASURED","promotion":"BLOCKED","routes":{},"input_pbr_sha256":source_hash}
    routes={
        "original_unrepaired":lambda:audit(args,source,"packed"),
        "repaired_untextured":lambda:audit(args,fresh_project(args,w/"repaired",candidate/"pbr/repaired.glb",pbr/"project.godot"),"packed"),
        "pbr_default":lambda:audit(args,pbr,"packed"),
        "pbr_uncompressed":lambda:audit(args,fresh_project(args,w/"precise",asset,pbr/"project.godot",True),"packed"),
        "pbr_prepack":lambda:audit(args,fresh_project(args,w/"prepack",asset,pbr/"project.godot",True,False),"prepack",20),
        "pbr_prepack_angle5":lambda:audit(args,fresh_project(args,w/"prepack-angle5",asset,pbr/"project.godot",True,False),"prepack",5),
        "pbr_prepack_angle45":lambda:audit(args,fresh_project(args,w/"prepack-angle45",asset,pbr/"project.godot",True,False),"prepack",45),
    }
    for label, action in routes.items():
        try:
            results["routes"][label]=action()
        except Exception as exc:
            results["routes"][label]={"status":"INCONCLUSIVE","error":str(exc)}
            results["status"]="INCONCLUSIVE"
    if args.family=="2012" and lod in (0,1):
        try:
            budget=read_request(candidate/"source/request.json")["triangle_budget"]
            results["reference_candidate_attributes"]=attribute_delta(root/"reference/source/staging/asset.glb",source/"asset.glb",budget)
            results["export_repeat"]=repeat_exports(args,w/"exports",candidate,lod)
        except Exception as exc:
            results["export_repeat"]={"status":"INCONCLUSIVE","error":str(exc)}
            results["status"]="INCONCLUSIVE"
    if digest(asset)!=source_hash:
        raise ValueError("diagnostic mutated candidate")
    (w/"report.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
    return results
