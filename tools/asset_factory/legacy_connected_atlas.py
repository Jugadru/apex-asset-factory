"""Measure a connected secondary UV atlas without replacing compatible sources."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
from asset_factory.build import HERE,digest,read_request
from asset_factory.lod import build_set
from asset_factory.stage_pbr import stage
from asset_factory.secure_run import run
from asset_factory.atlas_capture import capture_full_detail
from asset_factory.pixel_compare import compare_pngs
from asset_factory.legacy_authored_chain import FAMILIES,HISTORICAL,require,strict_log,marker,capture,verify_receipt
from asset_factory.legacy_compat_chain import compatibility_profile,verify_compatibility_profile
from asset_factory.legacy_authored_profile_probe import exact
from asset_factory.validate_glb import inspect,MAX_BYTES
from asset_factory.material_factory import generate
from asset_factory.paired_atlas_export import _encode
from asset_factory.paired_atlas_experiment import compare_layouts
from asset_factory.native_uv_audit import source_triangles
from asset_factory.connected_uv2_audit import audit,labels_for,compare_native,f32

def primitives(doc):
    return [p for m in doc["meshes"] for p in m["primitives"]]

def plan(args,w,source,budget):
    qa,doc,decoded=inspect(source,budget)
    require(sum("mesh" in n for n in doc["nodes"])==len({n["mesh"] for n in doc["nodes"] if "mesh" in n}),
            "shared instances unsupported in global atlas")
    parts=[{"positions":decoded[p["attributes"]["POSITION"]],
            "indices":[r[0] for r in decoded[p["indices"]]]} for p in primitives(doc)]
    inp=w/"input.json";inp.write_text(json.dumps(parts,allow_nan=False))
    plans=[]
    for trial in ("a","b"):
        out=w/("plan-"+trial+".json")
        log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
            "--python",str(HERE/"connected_uv2_blender.py"),"--",str(inp),str(out)],w,w/("unwrap-"+trial+".log"),180))
        require("APEX_CONTINUOUS_UV2_PLAN PASS" in log and out.is_file(),"native chart receipt missing")
        plans.append([[tuple(f32(v) for v in uv) for uv in rows] for rows in json.loads(out.read_text())])
    require(plans[0]==plans[1],"connected unwrap A/A differs")
    uv=plans[0]
    repair_receipt=None
    if args.layout == "connected":
        from asset_factory.connected_uv2_refine import refine_plan as pack_uvs
    else:
        from asset_factory.connected_uv2_repack import repair_plan as pack_uvs
    uv,repair_receipt=pack_uvs(parts,plans[0])
    repeat,repeat_receipt=pack_uvs(parts,plans[1])
    require(uv==repeat and repair_receipt==repeat_receipt,"repack A/A drift")
    labels=labels_for(parts,uv)
    packed=[(part["indices"],coords,[],[]) for part,coords in zip(parts,uv)]
    target=w/"atlas.glb"
    raw=_encode(doc,decoded,packed)
    require(len(raw)<=MAX_BYTES,"connected atlas GLB budget")
    with target.open("xb") as f:f.write(raw)
    result,ad,ax=inspect(target,budget,allow_uv2=True)
    require(qa["triangles"]==result["triangles"],"atlas triangle drift")
    for k in ("asset","nodes","scenes","scene","materials"):
        require(doc[k]==ad[k],"atlas metadata drift "+k)
    require(len(doc["meshes"])==len(ad["meshes"]) and len(primitives(doc))==len(primitives(ad)),"mesh coverage drift")
    for src,dst,coords in zip(primitives(doc),primitives(ad),uv):
        oi=[r[0] for r in decoded[src["indices"]]];ni=[r[0] for r in ax[dst["indices"]]]
        require(len(oi)==len(ni) and src["material"]==dst["material"],"index or material drift")
        for k in ("POSITION","NORMAL","TEXCOORD_0"):
            a=decoded[src["attributes"][k]];b=ax[dst["attributes"][k]]
            require(all(a[i]==b[j] for i,j in zip(oi,ni)),"original corner drift "+k)
        require([ax[dst["attributes"]["TEXCOORD_1"]][j] for j in ni]==coords,"UV2 plan drift")
    expected=list(source_triangles(ad,ax))
    structural=audit([[p[2:] for p in tri] for tri in expected],labels)
    baseline=compare_layouts([(p["positions"],p["indices"]) for p in parts],2048,adaptive=True)["paired"]
    structural["adaptive_cell_baseline"]=baseline
    structural["coverage_improved"]=structural["occupied_uv_fraction"]>baseline["occupied_uv_fraction"]
    structural["chart_count_reduced"]=structural["charts"]<baseline["charts"]
    structural["source_sha256"]=qa["sha256"]
    structural["atlas_sha256"]=result["sha256"]
    structural["plan_aa"]="PASS"
    structural["layout"]=args.layout
    if repair_receipt is not None:
        structural["repair"]=repair_receipt
    require(digest(source)==qa["sha256"],"atlas source changed")
    return target,expected,labels,structural

def evaluate(args,source,w,level,*,recovered_raw=None,production_recovery=None):
    row={"level":level,"status":"FAIL","promotion":"BLOCKED","native_blender":"NOT_RUN",
         "native_godot":"NOT_RUN","visual":"NOT_RUN","baking":"NOT_RUN","persisted_atlas":"NOT_RUN"}
    pbr=w/"baseline"
    original=source/"staging/asset.glb";original_sha=digest(original)
    size=FAMILIES[args.family]
    base=stage(source,original_sha,args.blender,args.godot,pbr,size,False,True,True,recovered_raw=recovered_raw,production_recovery=production_recovery)
    if recovered_raw is not None:row["recovered_source"]=base.get("recovered_source")
    if production_recovery is not None:row["archival_pre_atlas"]=base.get("archival_pre_atlas")
    require(base["status"]=="PASS","baseline stage: "+str(base.get("error")))
    a=base["asset"];row["triangles"]=a["triangles"]
    # The current geometry may improve independently of archival counts.
    # Actual triangle budgets, reduction ratios and native triangle accounting
    # remain enforced by build_set, inspect and verify_receipt.
    old_count=HISTORICAL[args.family].get(level,a["triangles"])
    row["historical_triangle_count"]={"reference":old_count,"current":a["triangles"],
        "status":"MATCH" if old_count==a["triangles"] else "INFORMATIONAL_DIFFERENCE"}
    budget=read_request(source/"request.json")["triangle_budget"]
    work=w/"atlas";work.mkdir()
    target,expected,labels,structural=plan(args,work,pbr/"repaired.glb",budget)
    row["structural"]=structural
    # Persist the receipt before native work; retain actual failure metrics.
    (w/"structural.json").write_text(json.dumps(structural,indent=2,allow_nan=False))
    if structural["status"]!="PASS" or not structural["coverage_improved"] or not structural["chart_count_reduced"]:
        row["error"]="connected atlas structural gate"
        return row
    editor=w/"editor";editor.mkdir()
    candidate=editor/"asset.glb"
    needs_tangents = args.layout in ("connected", "repair", "ordered")
    pbr_output=work/"pbr.glb" if needs_tangents else candidate
    new=generate(target,digest(target),pbr_output,budget,size,True,uv_atlas=True)
    require(new["maps"]==a["maps"] and new["triangles"]==a["triangles"] and new["materials"]==a["materials"],"PBR map drift")
    history=w/"historical"
    history_repeat=w/"historical-repeat"
    for h in (history,history_repeat):capture_full_detail(pbr/"staging",h,args.godot,a["sha256"])
    candidate_sha=new["sha256"]
    if needs_tangents:
        from asset_factory.connected_uv2_import import write_tangent_atlas
        tangent_output = candidate if args.layout=="ordered" else work/"with-tangents.glb"
        row["serialized_tangents"]=write_tangent_atlas(args.godot,pbr/"staging/asset.glb",
                                                       pbr_output,tangent_output,work/"prepack")
        require(row["serialized_tangents"]["parent_sha256"]==candidate_sha and
                row["serialized_tangents"]["reference_sha256"]==a["sha256"],"tangent provenance drift")
        candidate_sha=row["serialized_tangents"]["sha256"]
    if args.layout in ("connected", "repair"):
        from asset_factory.atlas_draw_order import write_draw_order
        write_draw_order(args.godot,history,tangent_output,candidate,work)
        candidate_sha=digest(candidate)
        row["standalone_glb_sha256"]=candidate_sha
    bl_uv=work/"blender-uv.json"
    log=strict_log(run([args.blender,"--background","--factory-startup","--threads","1","--python-exit-code","1",
         "--python",str(HERE/"pbr_blender.py"),"--",str(candidate),str(a["materials"]),str(size),
         "--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(bl_uv)],work,work/"blender.log",180))
    require(all(s in log for s in ("APEX_PBR_BLENDER PASS","APEX_TANGENT_BLENDER PASS",
            f"APEX_UV2_BLENDER PASS {a['triangles']}")),"Blender native atlas gate")
    row["native_blender"]=compare_native(expected,json.loads(bl_uv.read_text()),labels,True)
    shutil.copyfile(history/"project.godot",editor/"project.godot")
    (editor/"asset.glb.import").write_text(compatibility_profile((history/"asset.glb.import").read_text()))
    strict_log(run([args.godot,"--headless","--editor","--import","--path",str(editor)],editor,editor/"import.log",120))
    verify_compatibility_profile(editor/"asset.glb.import")
    if args.layout=="ordered":
        from asset_factory.connected_uv2_import import import_ordered_atlas
        shutil.copyfile(HERE/"legacy_authored_capture.gd",editor/"legacy_authored_capture.gd")
        standard_a=capture(args,editor,"editor","a")
        standard_b=capture(args,editor,"editor","b")
        aa=compare_pngs(standard_a,standard_b,960,540)
        ab=compare_pngs(history/"capture.png",standard_a,960,540)
        row["standard_import"]={"status":"PASS" if exact(aa) and exact(ab) else "FAIL","aa":aa,"ab":ab}
        require(exact(aa),"standard GLB control unstable")
        editor=w/"ordered"
        row["ordered_import"]=import_ordered_atlas(args.godot,history,candidate,editor,
                                                   a["sha256"],candidate_sha,a["triangles"])
    for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
        shutil.copyfile(HERE/name,editor/name)
    gd_uv=work/"godot-uv.json"
    log=strict_log(run([args.godot,"--headless","--path",str(editor),"--script","res://pbr_godot.gd","--",
         str(a["materials"]),str(size),"--uv-clean","--normal-maps","--uv-atlas","--uv-audit-output",str(gd_uv)],
         editor,editor/"pbr.log",90))
    require(all(s in log for s in ("APEX_PBR_GODOT PASS","APEX_TANGENT_GODOT PASS",
            f"APEX_UV2_GODOT PASS {a['triangles']}")),"Godot native atlas gate")
    row["native_godot"]=compare_native(expected,json.loads(gd_uv.read_text()),labels)
    receipt=marker(strict_log(run([args.godot,"--headless","--path",str(editor),"--script","res://lod_uv_audit.gd"],
                   editor,editor/"audit.log",90)),"MESH_AUDIT ")
    verify_receipt(receipt,a["triangles"])
    first=capture(args,editor,"editor","a");second=capture(args,editor,"editor","b")
    row["visual"]={k:compare_pngs(x,y,960,540) for k,x,y in (
        ("historical_aa",history/"capture.png",history_repeat/"capture.png"),("atlas_aa",first,second),
        ("historical_atlas",history/"capture.png",first))}
    require(digest(original)==original_sha and digest(target)==structural["atlas_sha256"]
            and digest(pbr_output)==new["sha256"] and digest(candidate)==candidate_sha and digest(pbr/"staging/asset.glb")==a["sha256"],"source hash drift")
    row["status"]="PASS" if (row["native_blender"]["status"]==row["native_godot"]["status"]=="PASS"
                               and all(exact(v) for v in row["visual"].values())) else "FAIL"
    row["native_mesh"]=receipt
    if args.persist and row["status"]=="PASS":
        from asset_factory.connected_uv2_persistence import persist_atlas
        row["persisted_atlas"]=persist_atlas(args,w,editor,history,history/"capture.png",
            expected,labels,a,size,receipt,first,candidate_sha)
    if (args.bake_all or args.bake_lod0 and level==0) and row["status"]=="PASS":
        from asset_factory.connected_uv2_bake import bake_probe
        row["baking"]=bake_probe(args,w/"bake",candidate,a["triangles"],candidate_sha)
        if args.bake_all:
            from asset_factory.connected_uv2_bake_fidelity import measure
            row["material_fidelity"]=measure(args,editor,w/"bake",candidate_sha)
    if (args.normal_lod0 or args.normal_diagnose or args.normal_winding) and level==0 and row["status"]=="PASS":
        from asset_factory.connected_uv2_normal import normal_probe
        row["normal_self"]=normal_probe(args,w/"normal",candidate,a["triangles"],candidate_sha,args.normal_diagnose,args.normal_winding)
        if args.normal_winding:
            row["winding_gate"]=row["normal_self"]["winding_probe"]["status"]
            row["hemisphere_gate"]=row["normal_self"]["normal"]["hemisphere_audit"]["status"]
            if row["winding_gate"] not in ("PASS","NOT_NEEDED"):
                row["status"]="FAIL"
                row["error"]="winding proxy not qualified"
        if args.normal_diagnose:
            row["hemisphere_gate"]=row["normal_self"]["normal"]["hemisphere_audit"]["status"]
            if row["hemisphere_gate"]!="PASS":
                row["status"]="FAIL"
                row["error"]="negative-Z interior normal texels"
    if (args.normal_index or args.normal_index_qualify or args.normal_proxy or args.normal_runtime or args.normal_sidecar) and level==0 and row["status"]=="PASS":
        from asset_factory.connected_uv2_normal import normal_probe
        from asset_factory.connected_uv2_normal_index import index_probe
        baseline=normal_probe(args,w/"index-baseline",candidate,a["triangles"],candidate_sha,True)
        row["normal_self"]=baseline
        row["index_probe"]=index_probe(args,w/"index-probe",candidate,a["triangles"],candidate_sha,baseline)
        if row["index_probe"]["status"] not in ("PASS","NOT_NEEDED"):
            row["status"]="FAIL"
            row["error"]="index-only winding probe not qualified"
        if args.normal_index_qualify and row["index_probe"]["status"]=="PASS":
            from asset_factory.connected_uv2_index_qualification import qualify
            row["index_qualification"]=qualify(args,w/"index-qualified",candidate,w/"index-probe"/"candidate.glb",
                editor,history,first,expected,labels,a,size,receipt,row["index_probe"])
            if row["index_qualification"]["status"]!="PASS":
                row["status"]="FAIL"
                row["error"]="index candidate topology/native/visual gate"
        if (args.normal_proxy or args.normal_runtime or args.normal_sidecar) and row["index_probe"]["status"]=="PASS":
            from asset_factory.connected_uv2_normal_proxy import probe
            row["normal_proxy"]=probe(args,w/"normal-proxy",candidate,w/"index-baseline",w/"index-probe",row["index_probe"])
            if row["normal_proxy"]["status"]!="PASS":
                row["status"]="FAIL"
                row["error"]="bake-only proxy texture diagnostic not qualified"
        if args.normal_runtime and row.get("normal_proxy",{}).get("status")=="PASS":
            from asset_factory.connected_uv2_normal_runtime import measure
            row["normal_runtime"]=measure(args,w/"normal-runtime",editor,w/"index-baseline",w/"index-probe",row["index_probe"],row["normal_proxy"],a["triangles"])
        if args.normal_sidecar and row.get("normal_proxy",{}).get("status")=="PASS":
            from asset_factory.connected_uv2_normal_sidecar import measure
            row["normal_sidecar"]=measure(args,w/"normal-sidecar",editor,w/"index-baseline",w/"index-probe",row["index_probe"],row["normal_proxy"],a["triangles"])
    if args.normal_all and row["status"]=="PASS":
        from asset_factory.connected_uv2_normal_all import evaluate as normal_all
        row["normal_all"]=normal_all(args,w/"normal-all",editor,candidate,a["triangles"],candidate_sha)
        if row["normal_all"]["status"]!="PASS":
            row["status"]="FAIL"
            row["error"]="all-LOD normal transfer diagnostic gate"
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=FAMILIES,required=True)
    p.add_argument("--layout",choices=("connected","repair","ordered"),default="connected")
    p.add_argument("--persist",action="store_true",help="additional isolated UV2 scene roundtrip")
    p.add_argument("--bake-lod0",action="store_true",help="isolated LOD0 texture-transfer probe")
    p.add_argument("--bake-all",action="store_true",help="all levels plus diagnostic channel fidelity")
    p.add_argument("--normal-lod0",action="store_true",help="self normal transfer and flat control")
    p.add_argument("--normal-diagnose",action="store_true",help="localize negative-Z normal texels; strict hemisphere gate")
    p.add_argument("--normal-winding",action="store_true",help="controlled disposable winding intervention")
    p.add_argument("--normal-index",action="store_true",help="index-only winding causal probe")
    p.add_argument("--normal-index-qualify",action="store_true",help="strict native and visual qualification of index candidate")
    p.add_argument("--normal-proxy",action="store_true",help="bake-only proxy texture on original mesh diagnostic")
    p.add_argument("--normal-runtime",action="store_true",help="Godot native normal direction diagnostic")
    p.add_argument("--normal-sidecar",action="store_true",help="original mesh UV2 corner frames without mesh repack")
    p.add_argument("--normal-all",action="store_true",help="strict all-level normal transfer and immutable mesh sidecar diagnostic")
    p.add_argument("--projection-preflight",action="store_true",help="measure piece-local LOD0-to-LOD1/2 correspondence")
    p.add_argument("--intelligent-projection",action="store_true",help="compare bounded alternative correspondence methods without selecting production maps")
    p.add_argument("--historical-diagnostics",action="store_true",help="optional archival byte recovery and historical native diagnostics; not acceptance gates")
    p.add_argument("--current-bake-all",action="store_true",help="bake all current qualified LODs after current quality gate")
    p.add_argument("--current-detail-transfer",action="store_true",help="native AO and full-resolution cross-LOD scalar/color projection after self bake")
    p.add_argument("--production-review",action="store_true",help="write hash-linked review inventory; never promote")
    for k in ("workspace","candidate-sha","blender","godot"):p.add_argument("--"+k,required=True)
    args=p.parse_args()
    require(not args.current_bake_all or args.intelligent_projection,"current bake requires intelligent projection gate")
    require(not args.current_detail_transfer or args.current_bake_all,"detail transfer requires current self baking")
    require(not args.production_review or args.current_detail_transfer,"production review requires detail qualification")
    require(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==args.candidate_sha,"checkout drift")
    w=Path(args.workspace).absolute()
    require(w.resolve()==w and not w.exists() and ROOT not in w.parents and w!=ROOT,"new external workspace")
    w.mkdir()
    result={"family":args.family,"layout":args.layout,"candidate_sha":args.candidate_sha,"status":"FAIL","promotion":"BLOCKED",
            "historical_520_gate":"UNCHANGED","compatibility_chain":"UNCHANGED","next_gen":"NOT_RUN","baking":"NOT_RUN","levels":[]}
    try:
        source=w/"source"
        built=build_set(HERE/("demo_wheel_"+args.family+".json"),args.blender,args.godot,source,False)
        require(built["status"]=="PASS","procedural source chain failed")
        for level in range(3):
            loc=w/f"level{level}";loc.mkdir()
            try:row=evaluate(args,source/f"lod{level}",loc,level)
            except Exception as exc:
                row={"level":level,"status":"FAIL","error":str(exc),"promotion":"BLOCKED"}
                if (loc/"structural.json").is_file():row["structural"]=json.loads((loc/"structural.json").read_text())
                logs=sorted(loc.rglob("*.log"),key=lambda x:x.stat().st_mtime)
                if logs:
                    lines=logs[-1].read_text(errors="replace").splitlines()
                    row["last_log"]=str(logs[-1].relative_to(loc))
                    row["last_errors"]=[x for x in lines if "Error" in x or "ERROR" in x][:8]
                    row["last_log_tail"]="\n".join(lines[-8:])[-1800:]
            result["levels"].append(row)
            print("APEX_CONNECTED_UV2_LEVEL "+json.dumps({"family":args.family,**row},sort_keys=True,allow_nan=False),flush=True)
        result["status"]="PASS" if len(result["levels"])==3 and all(row["status"]=="PASS" and (not args.persist or
            isinstance(row.get("persisted_atlas"),dict) and row["persisted_atlas"]["status"]=="PASS")
            and (not (args.bake_all or args.bake_lod0 and row["level"]==0) or isinstance(row.get("baking"),dict) and row["baking"]["status"]=="PASS")
            and (not args.bake_all or row.get("material_fidelity",{}).get("status")=="MEASURED")
            and (not (args.normal_lod0 or args.normal_diagnose or args.normal_winding) or row["level"]!=0 or row.get("normal_self",{}).get("status")=="PASS")
            and (not args.normal_diagnose or row["level"]!=0 or row.get("hemisphere_gate")=="PASS")
            and (not args.normal_winding or row["level"]!=0 or row.get("winding_gate") in ("PASS","NOT_NEEDED"))
            and (not args.normal_index or row["level"]!=0 or row.get("index_probe",{}).get("status") in ("PASS","NOT_NEEDED"))
            and (not args.normal_index_qualify or row["level"]!=0 or row.get("index_qualification",{}).get("status")=="PASS")
            and (not (args.normal_proxy or args.normal_runtime or args.normal_sidecar) or row["level"]!=0 or row.get("normal_proxy",{}).get("status")=="PASS")
            and (not args.normal_runtime or row["level"]!=0 or row.get("normal_runtime",{}).get("status")=="MEASURED")
            and (not args.normal_sidecar or row["level"]!=0 or row.get("normal_sidecar",{}).get("status")=="MEASURED")
            and (not args.normal_all or row.get("normal_all",{}).get("status")=="PASS")
            for row in result["levels"]) else "FAIL"
        if args.projection_preflight:
            require(result["status"]=="PASS","projection requires all three native atlas gates")
            from asset_factory.connected_uv2_projection_preflight import measure as preflight
            results=[]
            for level in (1,2):
                a,b=result["levels"][0],result["levels"][level]
                source=w/"level0"/"editor"/"asset.glb"
                target=w/f"level{level}"/"editor"/"asset.glb"
                receipt=preflight(args,w/f"projection-0-{level}",source,target,
                    a["standalone_glb_sha256"],b["standalone_glb_sha256"],a["triangles"],b["triangles"])
                results.append({"target_level":level,**receipt})
                print("APEX_PROJECTION_PAIR "+json.dumps({"family":args.family,**results[-1]},sort_keys=True,allow_nan=False),flush=True)
            result["projection_preflight"]={"status":"MEASURED","pairs":results,"promotion":"BLOCKED"}
        if args.intelligent_projection:
            require(result["status"]=="PASS","intelligent projection requires three native atlas gates")
            from asset_factory.connected_uv2_intelligent_projection import measure
            rows=[]
            for level in (1,2):
                a,b=result["levels"][0],result["levels"][level]
                receipt=measure(args,w/f"intelligent-0-{level}",w/"level0"/"editor"/"asset.glb",
                    w/f"level{level}"/"editor"/"asset.glb",a["standalone_glb_sha256"],b["standalone_glb_sha256"],
                    a["triangles"],b["triangles"],level)
                rows.append({"target_level":level,**receipt})
                print("APEX_INTELLIGENT_PAIR "+json.dumps({"family":args.family,**rows[-1]},sort_keys=True,allow_nan=False),flush=True)
            result["intelligent_projection"]={"status":"MEASURED","pairs":rows,"promotion":"BLOCKED"}
            if args.family=="2012" and args.historical_diagnostics:
                from asset_factory.connected_uv2_historical_native import qualify_historical
                try:
                    result["historical_native"]=qualify_historical(args,w,rows)
                except Exception as exc:
                    result["historical_native"]={"status":"FAIL","error":str(exc),"promotion":"BLOCKED"}
                    print("APEX_HISTORICAL_NATIVE_FAILURE "+json.dumps(result["historical_native"],sort_keys=True),flush=True)
            from asset_factory.connected_uv2_current_quality import assess
            result["current_quality"]=assess(args.family,result["levels"],rows)
            print("APEX_CURRENT_QUALITY "+json.dumps(result["current_quality"],sort_keys=True),flush=True)
            require(result["current_quality"]["status"]=="PASS","current asset quality gate failed")
            if args.current_bake_all:
                from asset_factory.connected_uv2_current_baking import run_all
                result["current_baking"]=run_all(args,w,result["levels"],rows,result["current_quality"])
                result["baking"]=result["current_baking"]["status"]
                require(result["baking"]=="PASS","current all-LOD baking gate failed")
                if args.current_detail_transfer:
                    from asset_factory.connected_uv2_current_detail_transfer import run_all as run_detail
                    result["current_detail_transfer"]=run_detail(args,w,result["levels"],rows,result["current_baking"])
                    require(result["current_detail_transfer"]["status"]=="PASS","current detail transfer/AO gate failed")
                    if args.production_review:
                        from asset_factory.production_review_manifest import build_manifest
                        result["production_review"]=build_manifest(args,w,result["levels"],rows,result["current_quality"],result["current_baking"],result["current_detail_transfer"])
        if args.normal_all:
            result["normal_all"]={"status":"PASS" if all(r.get("normal_all",{}).get("status")=="PASS" for r in result["levels"]) and len(result["levels"])==3 else "FAIL",
                "qualified_levels":sum(r.get("normal_all",{}).get("status")=="PASS" for r in result["levels"]),
                "scope":"normal transfer and native diagnostic only; no lit PBR qualification"}
    except Exception as exc:
        result["status"]="FAIL"
        result["error"]=str(exc)
    finally:
        (w/"connected-uv2.json").write_text(json.dumps(result,indent=2,allow_nan=False))
        print("APEX_CONNECTED_UV2_CHAIN "+json.dumps({k:v for k,v in result.items() if k!="levels"}|
           {"levels":[{k:v for k,v in row.items() if k in ("level","status","error")} for row in result["levels"]]},sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

if __name__=="__main__":sys.exit(main())
