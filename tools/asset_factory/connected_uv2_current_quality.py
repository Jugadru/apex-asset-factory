"""Current asset quality policy, independent of archival byte identity.

Acceptance never compares to historical SHA or pixels. Current input provenance
and same-run native/render checks remain mandatory in their respective stages.
A PASS authorizes the next experimental baking stage, not production promotion.
"""
import math

GRID_POINTS={"historical":4,"holdout":3,"extra":6}

def assess(family,levels,pairs):
    failures=[]
    def gate(condition,name):
        if not condition:failures.append(name)
    def status(row,key):
        return row.get(key,{}).get("status")=="PASS"
    def atlas(row,label):
        s=row.get("structural",{})
        gate(row.get("status")=="PASS" and status(row,"native_blender") and status(row,"native_godot"),label+":native")
        gate(s.get("status")=="PASS" and s.get("plan_aa")=="PASS" and
             all(s.get(k)==0 for k in ("overlap_pairs","degenerate","out_of_bounds","below_1_25px","chart_gap_violations"))
             and s.get("min_altitude_px",0)>=1.25 and s.get("min_atlas_border_px",0)>=2
             and s.get("min_chart_gap_lower_bound_px",0)>=4 and
             s.get("coverage_improved") is True and s.get("chart_count_reduced") is True,label+":atlas")
        gate(row.get("serialized_tangents",{}).get("status")=="STRUCTURAL_PASS",label+":tangents")
        mesh=row.get("native_mesh",{})
        gate(mesh.get("base_uv0_degenerate")==0 and mesh.get("lod_uv0_degenerate")==0 and
             mesh.get("triangles")==s.get("triangles") and s.get("triangles",0)>0,label+":mesh")
    def visual(row,keys,label):
        v=row.get("visual",{})
        gate(all(v.get(k,{}).get("changed_pixels")==0 and v.get(k,{}).get("max_channel_delta")==0
                 and v.get(k,{}).get("pixel_identity")=="PASS" for k in keys),label+":visual")
    gate(sorted(r.get("level",-1) for r in levels)==[0,1,2],"level coverage")
    gate(sorted(r.get("target_level",-1) for r in pairs)==[1,2],"pair coverage")
    for r in levels:
        label="lod"+str(r.get("level"))
        atlas(r,label);visual(r,("atlas_aa","historical_aa","historical_atlas"),label)
    total_samples=total_problems=total_recovered=0
    for r in pairs:
        label="pair"+str(r.get("target_level"))
        grids=r.get("current_projection_grids",{})
        gate(r.get("repeat")=="PASS",label+":same-input A/A")
        gate(set(grids)==set(GRID_POINTS),label+":grid coverage")
        for key,points in GRID_POINTS.items():
            g=grids.get(key,{})
            n=g.get("samples",-1);problems=g.get("problems",-1);recovered=g.get("recovered",-1)
            gate(g.get("status")=="PASS" and n==points*r.get("target_triangles",-1)
                 and 0<=problems<=n and recovered==problems and g.get("unresolved")==0,label+":"+key)
            if n>=0:total_samples+=n
            if problems>=0:total_problems+=problems
            if recovered>=0:total_recovered+=recovered
        if family=="2012":
            gate(r.get("corrected_cross_lod",{}).get("status")=="PASS",label+":cross-LOD")
            copies=r.get("steering_vehicle_copies",[])
            gate(sorted(c.get("level",-1) for c in copies)==([0,1] if r.get("target_level")==1 else [2]),label+":corrected LOD coverage")
            for c in copies:
                tag="corrected-lod"+str(c.get("level"))
                atlas(c,tag);visual(c,("corrected_atlas_aa","corrected_base_aa","corrected_base_atlas"),tag)
                gate(c.get("uv0",{}).get("status")=="PASS" and c.get("uv0",{}).get("uv_degenerate_after")==0,tag+":UV0")
                v=c.get("visual_localization",{})
                gate(v.get("status")=="PASS" and v.get("outside_contribution_pixels")==0 and v.get("hidden_changed_pixels")==0,tag+":localized visual change")
    return {"status":"PASS" if not failures else "FAIL","policy":"current-quality-v1",
            "samples":total_samples,"problems":total_problems,"recovered":total_recovered,
            "failures":failures,"historical_identity":"INFORMATIONAL",
            "baking_prerequisite":"PASS" if not failures else "BLOCKED",
            "production_promotion":"BLOCKED","scope":"sampled correspondence and native asset gates; not full texel qualification"}
