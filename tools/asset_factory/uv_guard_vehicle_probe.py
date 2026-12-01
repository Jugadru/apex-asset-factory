"""Real legacy vehicle feasibility, isolated from the strict original gate."""
import json
from pathlib import Path
import shutil
import subprocess
import time
from collections import Counter

from asset_factory.build import HERE, digest
from asset_factory.uv_guard import simplify
from asset_factory.uv_guard_flip import repair as flip_repair
from asset_factory.legacy_causal_probe import native_error

def run_probe(args, directory, mode, data):
    result=subprocess.run([args.godot,"--headless","--path",str(directory),"--script",
                           "res://uv_guard_probe.gd","--",mode,str(data)],
                          capture_output=True,text=True,timeout=180)
    (directory/(mode+"-"+data.stem+".log")).write_text(result.stdout+"\n"+result.stderr)
    rows=[x.removeprefix("APEX_UV_GUARD_PROBE ") for x in result.stdout.splitlines()
          if x.startswith("APEX_UV_GUARD_PROBE ")]
    if result.returncode or "ERROR:" in result.stdout+result.stderr or len(rows)!=1:
        raise ValueError(native_error(result.returncode,result.stdout,result.stderr,len(rows)))
    return json.loads(rows[0])

def evaluate(rows, *, allow_locked_destination=False):
    plans={}
    outcomes=[]
    reasons=Counter()
    for row in rows:
        ids=row["indices"]
        if len(ids)%3:
            raise ValueError("invalid native base index length")
        base=[tuple(ids[i:i+3]) for i in range(0,len(ids),3)]
        entries=[]
        # All stock targets, including already-valid stock LODs. Do not cherry pick.
        for target in row["targets"]:
            goal=int(target["target"])
            try:
                result=simplify(row["positions"],row["uv"],base,goal,uv2=row["uv2"] or None,
                                allow_locked_destination=allow_locked_destination)
            except ValueError as exc:
                result={"status":"BLOCKED","reason":str(exc),"target":goal,"triangles":len(base)}
            record={"surface":row["key"],"level":target["level"],"target":goal,
                    "stock_bad":target["stock_bad"],**{k:v for k,v in result.items() if k!="indices"}}
            outcomes.append(record)
            if result["status"]=="PASS":
                entries.append({"level":target["level"],"indices":result["indices"]})
            else:
                reasons[result["reason"]]+=1
        plans[row["key"]]=entries
    return plans,outcomes,dict(reasons)

def hybrid(rows, directed_plans):
    """Keep clean stock or flip its diagonal; otherwise reuse verified Directed.
    Native zero-area checks are necessary, not sufficient for production.
    """
    plans={}
    outcomes=[]
    for row in rows:
        key=row["key"]
        entries=[]
        fallback={e["level"]:e["indices"] for e in directed_plans[key]}
        for target in row["targets"]:
            level=target["level"]
            goal=target["target"]
            stock=target["stock_indices"]
            if len(stock)!=goal*3:
                raise ValueError("stock target count drift")
            try:
                result=flip_repair(row["positions"],row["uv"],stock,uv2=row["uv2"] or None)
            except ValueError as exc:
                result={"status":"BLOCKED","reason":str(exc)}
            record={"surface":key,"level":level,"target":goal,"stock_bad":target["stock_bad"],
                    "flip_probe":{k:v for k,v in result.items() if k!="indices"}}
            if result["status"]=="PASS":
                # A native bad count can differ from scalar Python arithmetic;
                # require actual flips if the stock native probe reported a fault.
                if target["stock_bad"]==0 or result["flips"]>0:
                    indices=result["indices"]
                    method="stock" if result["flips"]==0 else "diagonal_flip"
                else:
                    indices=fallback.get(level)
                    method="directed" if indices is not None else "blocked"
            else:
                indices=fallback.get(level)
                method="directed" if indices is not None else "blocked"
            record["method"]=method
            record["status"]="PASS" if indices is not None else "BLOCKED"
            if indices is not None:
                if len(indices)!=goal*3:
                    raise ValueError("hybrid count drift")
                entries.append({"level":level,"indices":indices})
            outcomes.append(record)
        plans[key]=entries
    return plans,outcomes


def diagnose_guard(args, root):
    directory=root/"guard"
    directory.mkdir()
    staging=root/"candidate/pbr/staging"
    original=staging/"asset.glb"
    checksum=digest(original)
    shutil.copyfile(original,directory/"asset.glb")
    shutil.copyfile(staging/"project.godot",directory/"project.godot")
    shutil.copyfile(HERE/"uv_guard_probe.gd",directory/"uv_guard_probe.gd")
    extracted=run_probe(args,directory,"extract",directory/"surfaces.json")
    rows=json.loads((directory/"surfaces.json").read_text())
    modes={}
    for name,policy in (("strict",False),("directed",True)):
        start=time.monotonic()
        plans,outcomes,reasons=evaluate(rows,allow_locked_destination=policy)
        elapsed=time.monotonic()-start
        if len(outcomes)!=extracted["stock_unique_levels"] or not outcomes:
            raise ValueError("incomplete unique native target matrix")
        proposal=directory/("proposal-"+name+".json")
        proposal.write_text(json.dumps(plans,allow_nan=False))
        observed=run_probe(args,directory,"verify",proposal)
        accepted=sum(x["status"]=="PASS" for x in outcomes)
        if observed["verified"]!=accepted or observed["stock_unique_levels"]!=len(outcomes):
            raise ValueError("incomplete native verification")
        modes[name]={"attempted":len(outcomes),"native_verified":accepted,
                     "blocked":len(outcomes)-accepted,"reasons":reasons,
                     "stock_clean":sum(x["stock_bad"]==0 for x in outcomes),
                     "stock_bad":sum(x["stock_bad"]>0 for x in outcomes),
                     "repaired_bad":sum(x["stock_bad"]>0 and x["status"]=="PASS" for x in outcomes),
                     "locked_destination_collapses":sum(x.get("locked_destination_collapses",0) for x in outcomes if x["status"]=="PASS"),
                     "seconds_python":elapsed}
        (directory/("outcomes-"+name+".json")).write_text(json.dumps(outcomes,indent=2,allow_nan=False)+"\n")
        if name=="strict":
            strict_outcomes=outcomes
        else:
            directed_plans=plans
    # Independent native verification. Do not let a hybrid failure erase the
    # measured strict/Directed receipts, or count unverified proposals as PASS.
    try:
        start=time.monotonic()
        plans,hybrid_outcomes=hybrid(rows,directed_plans)
        if len(hybrid_outcomes)!=extracted["stock_unique_levels"]:
            raise ValueError("hybrid target coverage")
        proposal=directory/"proposal-hybrid.json"
        proposal.write_text(json.dumps(plans,allow_nan=False))
        accepted=sum(x["status"]=="PASS" for x in hybrid_outcomes)
        observed=run_probe(args,directory,"verify",proposal)
        if observed["verified"]!=accepted or observed["stock_unique_levels"]!=len(hybrid_outcomes):
            raise ValueError("incomplete hybrid native verification")
        modes["hybrid"]={"status":"MEASURED","attempted":len(hybrid_outcomes),
            "native_verified":accepted,"blocked":len(hybrid_outcomes)-accepted,
            "methods":dict(Counter(x["method"] for x in hybrid_outcomes)),
            "repaired_bad":sum(x["stock_bad"]>0 and x["status"]=="PASS" for x in hybrid_outcomes),
            "stock_bad":sum(x["stock_bad"]>0 for x in hybrid_outcomes),
            "flip_blockers":dict(Counter(x["flip_probe"]["reason"] for x in hybrid_outcomes
                                        if x["flip_probe"]["status"]!="PASS")),
            "seconds_python_and_verify":time.monotonic()-start,
            "scope":"individual same-count targets, not full chain"}
        (directory/"outcomes-hybrid.json").write_text(json.dumps(hybrid_outcomes,indent=2,allow_nan=False)+"\n")
    except Exception as exc:
        modes["hybrid"]={"status":"INCONCLUSIVE","error":str(exc)}
    # Preserve the original report schema and baseline. Alternative remains separate.
    outcomes=strict_outcomes
    accepted=modes["strict"]["native_verified"]
    reasons=modes["strict"]["reasons"]
    elapsed=modes["strict"]["seconds_python"]
    if digest(original)!=checksum or digest(directory/"asset.glb")!=checksum:
        raise ValueError("original GLB changed")
    report={"status":"MEASURED","promotion":"BLOCKED","scope":"unique mesh surfaces, existing stock target counts only",
            "attempted":len(outcomes),"python_exact_targets":accepted,"native_verified":accepted,"alternatives":modes,
            "blocked":len(outcomes)-accepted,"reasons":reasons,
            "stock_bad_triangles":sum(x["stock_bad"] for x in outcomes),
            "seconds_python":elapsed,"source_sha256":checksum,"visual":"NOT_RUN","uv_overlap":"NOT_RUN",
            "missing_legacy_520_targets":"NOT_RUN","next_gen":"NOT_RUN","outcomes":outcomes}
    (directory/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    return report
