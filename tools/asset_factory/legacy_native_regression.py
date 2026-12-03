"""Compare the six original v0.3.0.2 vehicles with the candidate.

No UV2 generation or geometry rewriting beyond the historical opt-in UV repair.
Independent source checkouts and the same pinned engines. Not Next-Gen approval.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "09202c7ef11c87c164932bda1d1c7c67841a8fb0"
RECEIPT_BLOB = "cbab37e3077e62b697700eb037dc07311f9ecd2e"
CASES = {
    "2012": ((0, 256, 109, "2012-lod0-soft"),
             (1, 256, 65, "2012-lod1-soft"),
             (2, 256, 45, "2012-lod2-soft-final")),
    "gt": ((0, 256, 125, "gt-lod0-soft"), (2, 512, 53, "gt-lod2-512-soft")),
    "endurance": ((0, 256, 123, "endurance-lod0-soft"),),
}
EXPECTED_SWITCH = [0,0,1,1,2,2,1,1,0,2,0]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")


def git_blob(path):
    raw = path.read_bytes()
    return hashlib.sha1(("blob %d" % len(raw)).encode() + b"\0" + raw).hexdigest()


def git_head(repo):
    return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()


def history(reference):
    require(git_head(reference) == REFERENCE, "historical source revision mismatch")
    receipt = ROOT / "evidence/v0.3.0.2-native/summary.json"
    require(git_blob(receipt) == RECEIPT_BLOB, "historical receipt blob changed")
    data = json.loads(receipt.read_text())
    require(data["source_revision"] == REFERENCE, "historical receipt revision")
    for path, expected in data["source_blobs"].items():
        require(git_blob(reference / path) == expected, "historical source blob mismatch: " + path)
    require(len(data["source_blobs"]) == 20, "historical source coverage")
    return {v["name"]: v for v in data["variants"]}


def count_marker(path, marker):
    lines = path.read_text().splitlines()
    values = [re.fullmatch(re.escape(marker) + r"\s+(\d+)", x.strip()) for x in lines]
    numbers = [int(m.group(1)) for m in values if m]
    require(len(numbers) == 1, "expected exactly one native count: " + marker)
    return numbers[0]


def read_pbr_receipt(stage):
    report = json.loads((stage / "pbr-report.json").read_text())
    require(report["status"] == "PASS", "PBR stage failed: " + str(report.get("error")))
    a = report["asset"]
    require(a["normal_maps"] == "PASS" and a["uv_degenerate_triangles"] == 0,
            "normal map or UV0 regression")
    require(all(report["stages"].get(k) == "PASS" for k in
                ("source", "uv_repair", "textures", "blender_import", "godot_import", "capture")),
            "required PBR stages incomplete")
    return {"triangles": a["triangles"], "materials": a["materials"],
            "maps": a["maps"], "sha256": a["sha256"],
            "uv_degenerate_triangles": a["uv_degenerate_triangles"],
            "blender_tangents": count_marker(stage / "blender-import.log", "APEX_TANGENT_BLENDER PASS"),
            "godot_tangents": count_marker(stage / "godot-test.log", "APEX_TANGENT_GODOT PASS")}


def receipt_violations(report, historical):
    bad = []
    for k in ("triangles", "materials", "uv_degenerate_triangles", "blender_tangents", "godot_tangents"):
        if report.get(k) != historical[k]:
            bad.append(k + " historical count mismatch")
    maps = report.get("maps", [])
    if len(maps) != historical["maps"] or any(m.get("size") != historical["resolution"] for m in maps):
        bad.append("historical PBR map count/resolution mismatch")
    return bad


def lod_violations(report, expected):
    bad = []
    if report.get("lod_levels") != expected:
        bad.append("historical automatic surface LOD count mismatch")
    if report.get("base_uv0_degenerate") != 0:
        bad.append("base UV0 degenerate triangles")
    if report.get("lod_uv0_degenerate") != 0:
        bad.append("generated LOD UV0 degenerate triangles")
    return bad


def exact_png(report):
    return report.get("pixel_identity") == "PASS" and report.get("png_sha256_equal") is True


def worker(args):
    repo = Path(args.repo).resolve()
    sys.path.insert(0, str(repo / "tools"))
    from asset_factory.build import build, digest
    from asset_factory.stage_pbr import stage
    w = Path(args.workspace).resolve()
    w.mkdir()
    src = w / "source"
    source = build(repo / "tools/asset_factory" / ("demo_wheel_" + args.family + ".json"),
                   args.blender, args.godot, src, derived_lod=args.lod)
    require(source["status"] == "BUILT", "source build failed")
    report = stage(src, digest(src / "staging/asset.glb"), args.blender, args.godot,
                   w / "pbr", args.size, True, True, True,
                   **({"legacy_lod_case":f"{args.family}_LOD{args.lod}"} if repo == ROOT else {}))
    require(report["status"] == "PASS", "PBR failed: " + str(report.get("error")))
    # The positional call is identical for the historical and current stage API.
    # Its atlas parameter defaults to False in the candidate.


def run_worker(repo, args, w, lod, size):
    log = w.parent / (w.name + "-worker.log")
    cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "worker",
           "--repo", str(repo), "--workspace", str(w), "--family", args.family,
           "--lod", str(lod), "--size", str(size), "--blender", args.blender,
           "--godot", args.godot]
    with log.open("w") as f:
        result = subprocess.run(cmd, cwd=repo, stdout=f, stderr=subprocess.STDOUT, timeout=1200)
    if result.returncode:
        print(log.read_text(errors="replace")[-12000:], flush=True)
        for path in (w/"source/report.json", w/"pbr/pbr-report.json"):
            if path.is_file():
                print(path.read_text(errors="replace")[-16000:], flush=True)
        raise ValueError(w.name + " native worker failed")
    return read_pbr_receipt(w / "pbr")


def godot_run(args, project, script):
    p = subprocess.run([args.godot, "--headless", "--path", str(project),
                        "--script", "res://" + script], capture_output=True,
                       text=True, timeout=120)
    (project / (script + ".log")).write_text(p.stdout + "\n" + p.stderr)
    require(p.returncode == 0 and "ERROR:" not in p.stdout + p.stderr,
            "Godot fixture failed: " + script)
    return p.stdout


def extract_json(output, prefix):
    rows = [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]
    require(len(rows) == 1, "expected one native receipt: " + prefix)
    return json.loads(rows[0])


def lod_audit(args, stage):
    script = "lod_uv_audit.gd"
    shutil.copyfile(ROOT / "tools/asset_factory" / script, stage / script)
    return extract_json(godot_run(args, stage, script), "MESH_AUDIT ")


def run_case(args, root, reference, lod, size, expected, historical):
    from asset_factory.atlas_capture import capture_full_detail
    from asset_factory.pixel_compare import compare_pngs
    from asset_factory.validate_glb import compare
    from asset_factory.build import read_request
    root.mkdir()
    row = {"family": args.family, "lod": lod, "expected_lods": expected,
           "status": "FAIL", "violations": [], "promotion": "BLOCKED"}
    bad = row["violations"]
    for label, repo in (("reference", reference), ("candidate", ROOT)):
        w = root / label
        try:
            result = run_worker(repo, args, w, lod, size)
            row[label] = result
            bad.extend(label + ": " + x for x in receipt_violations(result, historical))
            staging = w / "pbr/staging"
            row[label + "_lod_audit"] = lod_audit(args, staging)
            # Keep the original strict gate. Report a reference failure separately.
            failures = lod_violations(row[label + "_lod_audit"], expected)
            row[label + "_lod_violations"] = failures
            if label == "candidate":
                bad.extend(label + ": " + x for x in failures)
            capture_full_detail(staging, w/"full", args.godot, result["sha256"])
            capture_full_detail(staging, w/"repeat", args.godot, result["sha256"])
            aa = compare_pngs(w/"full/capture.png", w/"repeat/capture.png", 960, 540)
            row[label + "_aa"] = aa
            if not exact_png(aa):
                bad.append(label + " full detail A/A mismatch")
        except Exception as exc:
            bad.append(label + ": " + str(exc))
    try:
        a, b = root/"reference", root/"candidate"
        ra, rb = row["reference"], row["candidate"]
        if ra["maps"] != rb["maps"]:
            bad.append("PBR map byte/hash regression")
        budget = read_request(ROOT/"tools/asset_factory"/("demo_wheel_"+args.family+".json"))["triangle_budget"]
        for path in ("source/staging/asset.glb", "pbr/repaired.glb"):
            result = compare(a/path, b/path, budget)
            row[path + "_comparison"] = result
            if result["status"] != "PASS":
                bad.append(path + " numeric/topology regression")
        for label, path in (("default_ab", "pbr/staging/capture.png"), ("full_ab", "full/capture.png")):
            row[label] = compare_pngs(a/path, b/path, 960, 540)
            if not exact_png(row[label]):
                bad.append(label + " exact visual mismatch")
        row["reference_same_lod_metrics"] = row["reference_lod_audit"] == row["candidate_lod_audit"]
        # The frozen reference contains known bad generated LODs. Compare its
        # base mesh independently while enforcing the historical target count
        # and zero generated UV defects on the candidate via lod_violations.
        ref = row["reference_lod_audit"]
        candidate = row["candidate_lod_audit"]
        for metric in ("triangles", "vertices", "base_uv0_degenerate"):
            if candidate[metric] != ref[metric]:
                bad.append("native base mesh differs from reference: " + metric)
        if candidate["mesh_buffer_bytes"] - candidate["lod_index_bytes"] != (
                ref["mesh_buffer_bytes"] - ref["lod_index_bytes"]):
            bad.append("native base mesh buffer size differs from reference")
    except Exception as exc:
        bad.append("comparison: " + str(exc))
    # Independent causal probes cannot turn a failed original gate into PASS.
    try:
        from asset_factory.legacy_causal_probe import diagnose
        row["causal_diagnostic"] = diagnose(args,root,lod)
    except Exception as exc:
        row["causal_diagnostic"] = {"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
    if (args.family=="2012" and lod in (0,1)) or (args.family=="endurance" and lod==0):
        try:
            from asset_factory.legacy_uv0_crossover import diagnose_crossover
            row["uv0_crossover"]=diagnose_crossover(args,root,size)
        except Exception as exc:
            row["uv0_crossover"]={"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
        print("APEX_UV0_CROSSOVER "+json.dumps({"family":args.family,"lod":lod,**row["uv0_crossover"]},
              sort_keys=True,allow_nan=False),flush=True)
    print("APEX_LEGACY_CAUSAL "+json.dumps({"family":args.family,"lod":lod,**row["causal_diagnostic"]},
          sort_keys=True,allow_nan=False),flush=True)
    try:
        from asset_factory.uv_guard_vehicle_probe import diagnose_guard
        row["uv_guard"] = diagnose_guard(args,root)
    except Exception as exc:
        row["uv_guard"] = {"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
    print("APEX_UV_GUARD_VEHICLE "+json.dumps({"family":args.family,"lod":lod,
          **{k:v for k,v in row["uv_guard"].items() if k!="outcomes"}},sort_keys=True,allow_nan=False),flush=True)
    try:
        from asset_factory.legacy_architecture_probe import investigate
        row["architecture"] = investigate(args,root,lod)
    except Exception as exc:
        row["architecture"] = {"status":"INCONCLUSIVE","error":str(exc),"promotion":"BLOCKED"}
    architecture = dict(row["architecture"])
    if "native_target_feasibility" in architecture:
        architecture["native_target_feasibility"] = {k:v for k,v in architecture["native_target_feasibility"].items() if k!="outcomes"}
    print("APEX_ARCHITECTURE "+json.dumps({"family":args.family,"lod":lod,**architecture},sort_keys=True,allow_nan=False),flush=True)
    row["status"] = "PASS" if not bad else "FAIL"
    return row


def switch_gate(args, root, rows, label):
    path = root / (label + "-switch")
    path.mkdir()
    source = root / "lod0" / label / "pbr/staging"
    shutil.copyfile(source/"project.godot", path/"project.godot")
    shutil.copyfile(ROOT/"tools/asset_factory/lod_switch.gd", path/"lod_switch.gd")
    maps = [r[label]["maps"] for r in rows]
    require(len(maps[0]) == 24 and maps[0] == maps[1] == maps[2], "2012 LOD map hash mismatch")
    for lod in (0,1,2):
        shutil.copyfile(root/("lod"+str(lod))/label/"pbr/staging/asset.glb",
                        path/("lod"+str(lod)+".glb"))
    p = subprocess.run([args.godot, "--headless", "--editor", "--import", "--path", str(path)],
                       capture_output=True, text=True, timeout=120)
    (path/"import.log").write_text(p.stdout+"\n"+p.stderr)
    require(p.returncode == 0 and "ERROR:" not in p.stdout+p.stderr, "switch import failed")
    r = extract_json(godot_run(args,path,"lod_switch.gd"),"APEX_LOD ")
    require(r["status"] == "PASS" and r["levels"] == EXPECTED_SWITCH and r["visible_roots"] == 1,
            "historical switch transitions differ")
    return {"status":"PASS", "steps":len(r["levels"]), "identical_map_hashes":24, "receipt":r}


def matrix(args):
    sys.path.insert(0, str(ROOT / "tools"))
    ref = Path(args.reference).resolve()
    require(ref != ROOT and git_head(ROOT) == args.candidate_sha, "candidate checkout mismatch")
    original = history(ref)
    w = Path(args.workspace).absolute()
    require(w.resolve() == w and not w.exists() and ROOT not in w.parents and ref not in w.parents,
            "new external workspace required")
    w.mkdir()
    rows = []
    for lod,size,count,name in CASES[args.family]:
        row = run_case(args,w/("lod"+str(lod)),ref,lod,size,count,original[name])
        rows.append(row)
        print("APEX_LEGACY_CASE "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    switches = {}
    if args.family == "2012":
        for label in ("reference","candidate"):
            try:
                switches[label] = switch_gate(args,w,rows,label)
            except Exception as exc:
                switches[label] = {"status":"FAIL","error":str(exc)}
    passed = all(r["status"] == "PASS" for r in rows) and all(x["status"] == "PASS" for x in switches.values())
    summary = {"family":args.family,"reference_sha":REFERENCE,"candidate_sha":args.candidate_sha,
               "cases":rows,"switch":switches,"status":"PASS" if passed else "FAIL",
               "next_gen":"NOT_RUN","uv2_atlas":"NOT_RUN","physical_gpu":"NOT_RUN","promotion":"BLOCKED"}
    dump(w/"legacy-regression.json",summary)
    print("APEX_LEGACY_SUMMARY "+json.dumps({k:v for k,v in summary.items() if k!="cases"} |
          {"cases":[{"lod":r["lod"],"status":r["status"],"violations":r["violations"],
                     "reference_lod_violations":r.get("reference_lod_violations",[])} for r in rows]},sort_keys=True),flush=True)
    return int(not passed)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode",required=True)
    for mode in ("matrix","worker"):
        q = sub.add_parser(mode)
        q.add_argument("--family",choices=CASES,required=True)
        for name in ("blender","godot","workspace"):
            q.add_argument("--"+name,required=True)
        if mode == "matrix":
            q.add_argument("--reference",required=True)
            q.add_argument("--candidate-sha",required=True)
        else:
            q.add_argument("--repo",required=True)
            q.add_argument("--lod",type=int,required=True)
            q.add_argument("--size",type=int,required=True)
    a = p.parse_args()
    return matrix(a) if a.mode == "matrix" else worker(a)


if __name__ == "__main__":
    raise SystemExit(main())
