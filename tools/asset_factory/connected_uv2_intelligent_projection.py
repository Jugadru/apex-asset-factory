"""Reproduce the exact baseline and compare projection candidates in isolation."""
import json
import subprocess
from asset_factory.build import HERE,digest
from asset_factory.legacy_authored_chain import require,marker,strict_log
from asset_factory.secure_run import run

EXPECTED={"2012":{1:(0,5),2:(96,5)},"gt":{1:(36,0),2:(127,0)},"endurance":{1:(0,0),2:(96,0)}}

# Exact per-component receipts from successful run 47512967898, all four ranges.
SPECIALIZED_BASELINE=json.loads('{"2012":{"1":{"Rim_L_F/alloy":[0,576,0,0,{},{}],"Rim_L_R/alloy":[0,576,0,0,{},{}],"Rim_R_F/alloy":[0,576,0,0,{},{}],"Rim_R_R/alloy":[0,576,0,0,{},{}]},"2":{"Rim_L_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_L_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}]}},"gt":{"1":{"Canopy/glass":[28,1314,14,0,{"boundary_edge":[[0,0,28,0],[2,0,26,0],[25,3,0,0],[25,3,0,0]],"boundary_ray":[[0,0,28,0],[1,0,27,0],[25,2,1,0],[26,2,0,0]]},{"boundary_edge":[[0,0,14,0],[1,0,13,0],[13,1,0,0],[13,1,0,0]],"boundary_ray":[[0,0,14,0],[1,0,13,0],[11,1,2,0],[13,1,0,0]]}],"Canopy/paint":[8,306,4,0,{"boundary_edge":[[0,0,8,0],[1,0,7,0],[7,0,1,0],[8,0,0,0]],"boundary_ray":[[0,0,8,0],[0,0,8,0],[3,0,5,0],[4,0,4,0]]},{"boundary_edge":[[0,0,4,0],[0,0,4,0],[4,0,0,0],[4,0,0,0]],"boundary_ray":[[0,0,4,0],[0,0,4,0],[2,0,2,0],[3,0,1,0]]}],"Rim_L_F/alloy":[0,576,0,0,{},{}],"Rim_L_R/alloy":[0,576,0,0,{},{}],"Rim_R_F/alloy":[0,576,0,0,{},{}],"Rim_R_R/alloy":[0,576,0,0,{},{}]},"2":{"Canopy/glass":[0,972,0,0,{},{}],"Canopy/paint":[31,264,22,0,{"boundary_edge":[[0,0,31,0],[0,0,31,0],[16,2,13,0],[29,2,0,0]],"boundary_ray":[[0,0,31,0],[0,0,31,0],[15,0,16,0],[31,0,0,0]]},{"boundary_edge":[[0,0,22,0],[0,0,22,0],[12,0,10,0],[20,2,0,0]],"boundary_ray":[[0,0,22,0],[0,0,22,0],[10,0,12,0],[21,0,1,0]]}],"Rim_L_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_L_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}]}},"endurance":{"1":{"Canopy/glass":[0,1620,0,0,{},{}],"Rim_L_F/alloy":[0,576,0,0,{},{}],"Rim_L_R/alloy":[0,576,0,0,{},{}],"Rim_R_F/alloy":[0,576,0,0,{},{}],"Rim_R_R/alloy":[0,576,0,0,{},{}]},"2":{"Canopy/glass":[0,1140,0,0,{},{}],"Rim_L_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_L_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_F/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}],"Rim_R_R/alloy":[24,288,24,0,{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]},{"radial_profile":[[0,0,24,0],[24,0,0,0],[24,0,0,0],[24,0,0,0]],"radial_ray":[[0,0,24,0],[0,0,24,0],[0,0,24,0],[0,0,24,0]]}]}}}')
OUTCOMES=("CANDIDATE","AMBIGUOUS","NO_CANDIDATE","candidate_geometric_opposite")

def compact_specialized(rows):
    def counts(methods):
        return {name:[[values[limit][status] for status in OUTCOMES]
                      for limit in ("0.005","0.02","0.05","0.1")] for name,values in methods.items()}
    return {r["component"]+"/"+r["material"]:[
        r["historical_problem_count"],r["holdout_samples"],r["holdout_misses"],r["holdout_opposite"],
        counts(r["methods"]),counts(r["holdout_methods"])] for r in rows}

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
        require(compact_specialized(row["specialized_components"])==SPECIALIZED_BASELINE[args.family][str(level)],
                "previous specialized outcomes drift")
        require(row["followup_controls"]=="PASS" and
                log.splitlines().count("APEX_FOLLOWUP_PROJECTION_CONTROLS PASS")==1,
                "missing followup controls")
        followup_keys=set()
        for part in row["followup_components"]:
            key=(part["component"],part["material"]);original=components[key]
            require(key not in followup_keys,"duplicate followup component")
            followup_keys.add(key)
            require(part["historical_count"]==original["misses"]+original["opposite"] and
                    part["holdout_samples"]==original["samples"]//4*3,
                    "followup sample drift")
            full=original["followup_records"]
            require(len(full)==1 and len(full[0]["records"])==part["historical_count"] and
                    len(full[0]["holdout_records"])==part["holdout_count"],"followup record drift")
            method="oriented_surface" if key==("Steering_Rim","carbon") else "boundary_transport"
            if method=="oriented_surface":
                require(len(part["orientation_diagnostics"])==original["opposite"],
                        "steering orientation diagnosis coverage")
            else:
                require(part["holdout_count"]==len(original["specialized_holdout_records"]),
                        "boundary holdout count drift")
            for records,summary in ((full[0]["records"],part["methods"]),
                                    (full[0]["holdout_records"],part["holdout_methods"])):
                require(set(summary)==({method} if records else set()),"followup method coverage")
                if not records:continue
                for limit in ("0.005","0.02","0.05","0.1"):
                    outcomes=[r["methods"][method][limit] for r in records]
                    require(summary[method][limit]=={state:sum(o["status"]==state for o in outcomes)
                            for state in OUTCOMES[:3]},"followup outcome accounting")
                    for o in outcomes:
                        if o["status"]=="CANDIDATE":
                            c=o["candidate"]
                            require(c["geometric_dot"]>=0 and c["authored_dot"]>=.5 and
                                    c["distance_fraction"]<=float(limit),"followup orientation/range drift")
                            if method=="boundary_transport":
                                require(c["target_boundary_fraction"]<=float(limit) and
                                        c["seam_displacement_fraction"]<=float(limit) and
                                        c["interior_depth_fraction"]>0,"boundary transport collapse/range")
        require(followup_keys=={k for k in components if k==("Steering_Rim","carbon")
                        or (k[0]=="Canopy" and k[1] in ("paint","glass"))},"followup component coverage")
        receipts.append(row)
    require(receipts[0]==receipts[1],"projection experiment A/A drift")
    require(digest(source)==source_sha and digest(target)==target_sha,"projection asset mutated")
    row=receipts[0]
    (w/"receipt.json").write_text(json.dumps(row,indent=2,allow_nan=False))
    return {k:v for k,v in row.items() if k not in ("records","components")}|{
        "repeat":"PASS","problem_records_sha256":digest(w/"receipt.json"),
        "problem_components":[{k:v for k,v in r.items() if k not in ("specialized_holdout_records","followup_records")}
                              for r in row["components"] if r["misses"] or r["opposite"]]}
