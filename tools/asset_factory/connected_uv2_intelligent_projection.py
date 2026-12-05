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

# Native run 47515028465, preserve prior follow-up outcomes and individual diagnoses.
FOLLOWUP_BASELINE=json.loads('{"2012":{"1":[{"component":"Steering_Rim","historical_count":5,"holdout_count":5,"holdout_methods":{"oriented_surface":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.02":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.05":{"AMBIGUOUS":0,"CANDIDATE":3,"NO_CANDIDATE":2},"0.1":{"AMBIGUOUS":0,"CANDIDATE":3,"NO_CANDIDATE":2}}},"holdout_samples":708,"material":"carbon","methods":{"oriented_surface":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":4},"0.02":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":4},"0.05":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.1":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3}}},"orientation_diagnostics":[{"nearby_primitives":40,"orientation_filtered":2,"original":{"authored_dot":1,"barycentric":[0.20000026477251934,0.6000000000000022,0.19999973522747846],"direction":"original","distance_fraction":2.126092640487308e-8,"face":113,"geometric_dot":-0.7686232328414917,"point_fraction":[-0.3298098444635504,1.2496362924706899,-1.1941825236970325],"source_normal":[1,0,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":2,"source_geometry_vs_authored":-0.7686232328414917,"source_geometry_vs_target_geometry":1.0000000596046448,"target_face":113,"target_geometry_vs_authored":-0.7686232328414917},{"nearby_primitives":40,"orientation_filtered":2,"original":{"authored_dot":1,"barycentric":[0.2000002647725193,0.20000000000000442,0.5999997352274763],"direction":"original","distance_fraction":2.126092640487308e-8,"face":113,"geometric_dot":-0.7686232328414917,"point_fraction":[-0.3298098444635504,1.2496362924706899,-1.1840946393364484],"source_normal":[1,0,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":3,"source_geometry_vs_authored":-0.7686232328414917,"source_geometry_vs_target_geometry":1.0000000596046448,"target_face":113,"target_geometry_vs_authored":-0.7686232328414917},{"nearby_primitives":40,"orientation_filtered":14,"original":{"authored_dot":1,"barycentric":[0.6000000000000001,0.20000057411930583,0.1999994258806941],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.29937801745393533,1.3632095249706477,-1.1891385815167403],"source_normal":[0,1,0]},"outcome":{"candidate":{"authored_dot":0.7071067811865475,"barycentric":[0,0.39999999999999786,0.6000000000000021],"direction":"oriented_surface","distance_fraction":0.03578935988153165,"face":103,"geometric_dot":0.7071066498756409,"point_fraction":[-0.30545098847222324,1.3984798710896311,-1.1891385815167403],"source_geometry_vs_authored":0.9999999701976776,"source_geometry_vs_target_geometry":0.5768662020564079,"source_normal":[-0.7071067811865475,0.7071067811865475,0]},"status":"CANDIDATE"},"sample":1,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"target_face":122,"target_geometry_vs_authored":-0.16968637704849243},{"nearby_primitives":51,"orientation_filtered":6,"original":{"authored_dot":1,"barycentric":[0.20000000000000018,0.20000029713996414,0.5999997028600357],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.28723205415643305,1.2926685776015643,-1.1992264658773246],"source_normal":[0,1,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":3,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"target_face":122,"target_geometry_vs_authored":-0.16968637704849243},{"nearby_primitives":40,"orientation_filtered":5,"original":{"authored_dot":1,"barycentric":[0.2,0.4000006798861681,0.3999993201138318],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.29330504643564737,1.3279390938079587,-1.1992264658773246],"source_normal":[0,1,0]},"outcome":{"candidate":{"authored_dot":1,"barycentric":[0.6000006597255448,0.2000000000000011,0.19999934027445412],"direction":"oriented_surface","distance_fraction":2.126092640487308e-8,"face":123,"geometric_dot":0.16968636214733124,"point_fraction":[-0.29330502517472096,1.3279390938079587,-1.1992264658773246],"source_geometry_vs_authored":0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"source_normal":[0,1,0]},"status":"CANDIDATE"},"sample":1,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":-1.0000000093132257,"target_face":123,"target_geometry_vs_authored":0.16968637704849243}]}],"2":[{"component":"Steering_Rim","historical_count":5,"holdout_count":5,"holdout_methods":{"oriented_surface":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.02":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.05":{"AMBIGUOUS":0,"CANDIDATE":3,"NO_CANDIDATE":2},"0.1":{"AMBIGUOUS":0,"CANDIDATE":3,"NO_CANDIDATE":2}}},"holdout_samples":708,"material":"carbon","methods":{"oriented_surface":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":4},"0.02":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":4},"0.05":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3},"0.1":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":3}}},"orientation_diagnostics":[{"nearby_primitives":40,"orientation_filtered":2,"original":{"authored_dot":1,"barycentric":[0.20000026477251934,0.6000000000000022,0.19999973522747846],"direction":"original","distance_fraction":2.126092640487308e-8,"face":113,"geometric_dot":-0.7686232328414917,"point_fraction":[-0.3298098444635504,1.2496362924706899,-1.1941825236970325],"source_normal":[1,0,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":2,"source_geometry_vs_authored":-0.7686232328414917,"source_geometry_vs_target_geometry":1.0000000596046448,"target_face":113,"target_geometry_vs_authored":-0.7686232328414917},{"nearby_primitives":40,"orientation_filtered":2,"original":{"authored_dot":1,"barycentric":[0.2000002647725193,0.20000000000000442,0.5999997352274763],"direction":"original","distance_fraction":2.126092640487308e-8,"face":113,"geometric_dot":-0.7686232328414917,"point_fraction":[-0.3298098444635504,1.2496362924706899,-1.1840946393364484],"source_normal":[1,0,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":3,"source_geometry_vs_authored":-0.7686232328414917,"source_geometry_vs_target_geometry":1.0000000596046448,"target_face":113,"target_geometry_vs_authored":-0.7686232328414917},{"nearby_primitives":40,"orientation_filtered":14,"original":{"authored_dot":1,"barycentric":[0.6000000000000001,0.20000057411930583,0.1999994258806941],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.29937801745393533,1.3632095249706477,-1.1891385815167403],"source_normal":[0,1,0]},"outcome":{"candidate":{"authored_dot":0.7071067811865475,"barycentric":[0,0.39999999999999786,0.6000000000000021],"direction":"oriented_surface","distance_fraction":0.03578935988153165,"face":103,"geometric_dot":0.7071066498756409,"point_fraction":[-0.30545098847222324,1.3984798710896311,-1.1891385815167403],"source_geometry_vs_authored":0.9999999701976776,"source_geometry_vs_target_geometry":0.5768662020564079,"source_normal":[-0.7071067811865475,0.7071067811865475,0]},"status":"CANDIDATE"},"sample":1,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"target_face":122,"target_geometry_vs_authored":-0.16968637704849243},{"nearby_primitives":51,"orientation_filtered":6,"original":{"authored_dot":1,"barycentric":[0.20000000000000018,0.20000029713996414,0.5999997028600357],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.28723205415643305,1.2926685776015643,-1.1992264658773246],"source_normal":[0,1,0]},"outcome":{"candidate":null,"status":"NO_CANDIDATE"},"sample":3,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"target_face":122,"target_geometry_vs_authored":-0.16968637704849243},{"nearby_primitives":40,"orientation_filtered":5,"original":{"authored_dot":1,"barycentric":[0.2,0.4000006798861681,0.3999993201138318],"direction":"original","distance_fraction":0,"face":122,"geometric_dot":-0.16968636214733124,"point_fraction":[-0.29330504643564737,1.3279390938079587,-1.1992264658773246],"source_normal":[0,1,0]},"outcome":{"candidate":{"authored_dot":1,"barycentric":[0.6000006597255448,0.2000000000000011,0.19999934027445412],"direction":"oriented_surface","distance_fraction":2.126092640487308e-8,"face":123,"geometric_dot":0.16968636214733124,"point_fraction":[-0.29330502517472096,1.3279390938079587,-1.1992264658773246],"source_geometry_vs_authored":0.16968636214733124,"source_geometry_vs_target_geometry":1.0000000093132257,"source_normal":[0,1,0]},"status":"CANDIDATE"},"sample":1,"source_geometry_vs_authored":-0.16968636214733124,"source_geometry_vs_target_geometry":-1.0000000093132257,"target_face":123,"target_geometry_vs_authored":0.16968637704849243}]}]},"gt":{"1":[{"component":"Canopy","historical_count":28,"holdout_count":14,"holdout_methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":14},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":14},"0.05":{"AMBIGUOUS":0,"CANDIDATE":12,"NO_CANDIDATE":2},"0.1":{"AMBIGUOUS":0,"CANDIDATE":12,"NO_CANDIDATE":2}}},"holdout_samples":1314,"material":"glass","methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":28},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":28},"0.05":{"AMBIGUOUS":0,"CANDIDATE":20,"NO_CANDIDATE":8},"0.1":{"AMBIGUOUS":0,"CANDIDATE":20,"NO_CANDIDATE":8}}}},{"component":"Canopy","historical_count":8,"holdout_count":4,"holdout_methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":4},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":4},"0.05":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":4},"0.1":{"AMBIGUOUS":0,"CANDIDATE":3,"NO_CANDIDATE":1}}},"holdout_samples":306,"material":"paint","methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":8},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":8},"0.05":{"AMBIGUOUS":0,"CANDIDATE":2,"NO_CANDIDATE":6},"0.1":{"AMBIGUOUS":0,"CANDIDATE":5,"NO_CANDIDATE":3}}}}],"2":[{"component":"Canopy","historical_count":0,"holdout_count":0,"holdout_methods":{},"holdout_samples":972,"material":"glass","methods":{}},{"component":"Canopy","historical_count":31,"holdout_count":22,"holdout_methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":22},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":22},"0.05":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":21},"0.1":{"AMBIGUOUS":0,"CANDIDATE":9,"NO_CANDIDATE":13}}},"holdout_samples":264,"material":"paint","methods":{"boundary_transport":{"0.005":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":31},"0.02":{"AMBIGUOUS":0,"CANDIDATE":0,"NO_CANDIDATE":31},"0.05":{"AMBIGUOUS":0,"CANDIDATE":1,"NO_CANDIDATE":30},"0.1":{"AMBIGUOUS":0,"CANDIDATE":17,"NO_CANDIDATE":14}}}}]},"endurance":{"1":[{"component":"Canopy","historical_count":0,"holdout_count":0,"holdout_methods":{},"holdout_samples":1620,"material":"glass","methods":{}}],"2":[{"component":"Canopy","historical_count":0,"holdout_count":0,"holdout_methods":{},"holdout_samples":1140,"material":"glass","methods":{}}]}}')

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
        require([{k:v for k,v in part.items() if k!="revision"} for part in row["followup_components"]]
                ==FOLLOWUP_BASELINE[args.family][str(level)],"previous followup receipt drift")
        require(row["revision_controls"]=="PASS" and
                log.splitlines().count("APEX_REVISION_PROJECTION_CONTROLS PASS")==1,
                "missing revision controls")
        for part in row["followup_components"]:
            key=(part["component"],part["material"]);full=components[key]["followup_records"][0]
            rev=part["revision"];method=rev["method"]
            require(method==("exact_triangle" if key==("Steering_Rim","carbon") else "cabin_interval"),
                    "revision method mismatch")
            for group,records in (("historical",full["records"]),("holdout",full["holdout_records"])):
                reasons={}
                for r in records:
                    reason=r["revision"]["diagnostics"]["status"]
                    reasons[reason]=reasons.get(reason,0)+1
                    require(set(r["revision"]["methods"])=={method},"revision record method")
                require(rev[group+"_reasons"]==reasons,"revision reason coverage")
                for limit in ("0.005","0.02","0.05","0.1"):
                    outcomes=[r["revision"]["methods"][method][limit] for r in records]
                    require(rev[group][limit]=={state:sum(o["status"]==state for o in outcomes)
                            for state in OUTCOMES[:3]},"revision outcome accounting")
                    for o in outcomes:
                        if o["status"]!="CANDIDATE":continue
                        c=o["candidate"]
                        require(c["geometric_dot"]>=0 and c["authored_dot"]>=.5 and
                                c["distance_fraction"]<=float(limit),"revision orientation/range")
                        if method=="exact_triangle":
                            require(c["distance_fraction"]<=1e-6 and c["authored_dot"]>=1-1e-6,
                                    "exact identity tolerance")
                        else:
                            require(0<c["transverse"]<1 and 0<c["relative_depth"]<1 and
                                    c["source_interval"][0]<c["source_longitudinal"]<c["source_interval"][1] and
                                    c["target_interval"][0]<c["target_longitudinal"]<c["target_interval"][1],
                                    "cabin material interval interior")
            if method=="exact_triangle":
                require(len(rev["identity_cases"])==part["historical_count"],"identity case coverage")
        receipts.append(row)
    require(receipts[0]==receipts[1],"projection experiment A/A drift")
    require(digest(source)==source_sha and digest(target)==target_sha,"projection asset mutated")
    row=receipts[0]
    (w/"receipt.json").write_text(json.dumps(row,indent=2,allow_nan=False))
    return {k:v for k,v in row.items() if k not in ("records","components")}|{
        "repeat":"PASS","problem_records_sha256":digest(w/"receipt.json"),
        "problem_components":[{k:v for k,v in r.items() if k not in ("specialized_holdout_records","followup_records")}
                              for r in row["components"] if r["misses"] or r["opposite"]]}
