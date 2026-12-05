"""Reproduce the exact baseline and compare projection candidates in isolation."""
import json
import subprocess
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

EXPECTED={"2012":{1:(0,5),2:(96,5)},"gt":{1:(36,0),2:(127,0)},"endurance":{1:(0,0),2:(96,0)}}

def measure(args,w,source,target,source_sha,target_sha,source_triangles,target_triangles,level):
    require(digest(source)==source_sha and digest(target)==target_sha,"projection source provenance")
    w.mkdir()
    receipts=[]
    for trial in ("a","b"):
        out=w/(trial+".json");logfile=w/(trial+".log")
        try:
            log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1",
                "--python-exit-code","1","--python",str(HERE/"connected_uv2_intelligent_projection_blender.py"),
                "--",str(source),str(target),str(out)],w,logfile,180))
        except (subprocess.SubprocessError,ValueError):
            if logfile.is_file():
                with logfile.open("rb") as stream:
                    stream.seek(max(0,logfile.stat().st_size-16384))
                    print("APEX_INTELLIGENT_PROJECTION_FAILURE "+stream.read(16384).decode("utf-8",errors="replace"),flush=True)
            raise
        row=json.loads(out.read_text())
        require(marker(log,"APEX_INTELLIGENT_PROJECTION ")=={k:v for k,v in row.items() if k not in ("components","records")},"candidate receipt mismatch")
        require(row["status"]=="MEASURED" and row["source_sha256"]==source_sha and row["target_sha256"]==target_sha
                and row["source_triangles"]==source_triangles and row["target_triangles"]==target_triangles
                and row["samples"]==4*target_triangles,"candidate input drift")
        require((row["misses"],row["opposite"])==EXPECTED[args.family][level],"historical problem count drift")
        require(len(row["records"])==row["misses"]+row["opposite"],"incomplete failure localization")
        require(row["specialized_controls"]=="PASS" and
                log.splitlines().count("APEX_SPECIALIZED_PROJECTION_CONTROLS PASS")==1,
                "missing native specialized controls")
        components={(r["component"],r["material"]):r for r in row["components"]}
        for part in row["specialized_components"]:
            key=(part["component"],part["material"]);original=components[key]
            require(part["historical_problem_count"]==original["misses"]+original["opposite"],
                    "specialized historical coverage")
            require(part["holdout_samples"]==original["samples"]//4*3 and
                    len(original["specialized_holdout_records"])==part["holdout_misses"]+part["holdout_opposite"],
                    "specialized holdout coverage")
            for summary,count in ((part["methods"],part["historical_problem_count"]),
                                  (part["holdout_methods"],part["holdout_misses"]+part["holdout_opposite"])):
                expected={"radial_ray","radial_profile"} if part["kind"]=="rim" else {"boundary_ray","boundary_edge"}
                require(set(summary)==(expected if count else set()),"specialized method coverage")
                for method in summary.values():
                    require(set(method)=={"0.005","0.02","0.05","0.1"},"specialized range drift")
                    for limit in method.values():
                        require(sum(limit[k] for k in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE"))==count
                                and 0<=limit["candidate_geometric_opposite"]<=limit["CANDIDATE"],
                                "specialized outcome accounting")
        require(sum(r["historical_problem_count"] for r in row["specialized_components"])
                ==row["misses"],"incomplete rim/canopy historical coverage")
        receipts.append(row)
    require(receipts[0]==receipts[1],"projection experiment A/A drift")
    require(digest(source)==source_sha and digest(target)==target_sha,"projection asset mutated")
    row=receipts[0]
    (w/"receipt.json").write_text(json.dumps(row,indent=2,allow_nan=False))
    return {k:v for k,v in row.items() if k not in ("records","components")}|{
        "repeat":"PASS","problem_records_sha256":digest(w/"receipt.json"),
        "problem_components":[{k:v for k,v in r.items() if k!="specialized_holdout_records"}
                              for r in row["components"] if r["misses"] or r["opposite"]]}
