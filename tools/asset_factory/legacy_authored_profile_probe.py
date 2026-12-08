"""Read-only, same-GLB import profile isolation for legacy authored visuals."""
import json
from pathlib import Path
import re
import shutil
from asset_factory.build import HERE,digest
from asset_factory.secure_run import run
from asset_factory.pixel_compare import compare_pngs

KEYS=("meshes/generate_lods","meshes/ensure_tangents","meshes/create_shadow_meshes",
      "meshes/light_baking","meshes/force_disable_compression",
      "gltf/embedded_image_handling","gltf/texture_map_mode","import_script/path")

def profile_params(text):
    section=text.split("[params]",1)
    if len(section)!=2:
        raise ValueError("missing params section")
    out={}
    for key in KEYS:
        found=re.findall(r"^"+re.escape(key)+r"=(.*)$",section[1],re.M)
        if len(found)>1:
            raise ValueError("duplicate profile key: "+key)
        if found:
            out[key]=found[0]
    return out


def change_profile(text,updates):
    original=profile_params(text)
    if not set(updates)<=set(KEYS):
        raise ValueError("unsupported profile change")
    before,params=text.split("[params]",1)
    for key,value in updates.items():
        if key in original:
            params=re.sub(r"^"+re.escape(key)+r"=.*$",lambda _:key+"="+value,params,flags=re.M)
        else:
            params=params.rstrip()+"\n"+key+"="+value+"\n"
    new=before+"[params]"+params
    if profile_params(new)!=original|updates:
        raise ValueError("unexpected profile drift")
    return new


def import_text(text):
    # Regenerate remap/deps in each fresh workspace; preserve historical params.
    if "[params]" not in text:
        raise ValueError("missing import parameters")
    header='[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n'
    return header+"[params]"+text.split("[params]",1)[1]


def exact(receipt):
    return (receipt.get("pixel_identity")=="PASS" and receipt.get("png_sha256_equal") is True
            and receipt.get("changed_pixels")==0)


def diagnose(args,w,source,historical,authored,profile,authored_png,capture):
    out=w/"profile-isolation"
    out.mkdir()
    sha=digest(source)
    h=import_text((historical/"asset.glb.import").read_text())
    a=import_text((authored/"asset.glb.import").read_text())
    hp,ap=profile_params(h),profile_params(a)
    if hp.get("meshes/force_disable_compression")!="true" or hp.get("meshes/generate_lods")!="true":
        raise ValueError("unexpected historical import profile")
    if ap.get("meshes/generate_lods")!="false" or ap.get("import_script/path")!='"res://preserve_authored_mesh.gd"':
        raise ValueError("unexpected authored import profile")
    # Both same-script controls plus isolating individual import differences.
    configs={"historical_control":h,"authored_control":a,
             "historical_no_auto":change_profile(h,{"meshes/generate_lods":"false"}),
             "authored_no_hook":change_profile(a,{"import_script/path":'""'})}
    for key in ("gltf/embedded_image_handling","gltf/texture_map_mode","meshes/ensure_tangents",
                "meshes/create_shadow_meshes","meshes/light_baking"):
        if key in ap and hp.get(key)!=ap[key]:
            configs["historical_"+key.replace("/","_")]=change_profile(h,{key:ap[key]})
    result={"status":"MEASURED","promotion":"BLOCKED","source_sha256":sha,
            "historical_params":hp,"authored_params":ap,"routes":{}}
    for name,config in configs.items():
        try:
            d=out/name
            d.mkdir()
            shutil.copyfile(source,d/"asset.glb")
            shutil.copyfile(historical/"project.godot",d/"project.godot")
            shutil.copyfile(HERE/"legacy_authored_capture.gd",d/"legacy_authored_capture.gd")
            shutil.copyfile(profile/"preserve_authored_mesh.gd",d/"preserve_authored_mesh.gd")
            (d/"asset.glb.import").write_text(config)
            log=run([args.godot,"--headless","--editor","--import","--path",str(d)],d,d/"import.log",120)
            if any(x in log for x in ("ERROR:","SCRIPT ERROR","Parse Error:")):
                raise ValueError("profile import error")
            actual=profile_params((d/"asset.glb.import").read_text())
            expected=profile_params(config)
            if any(actual.get(k)!=v for k,v in expected.items()):
                raise ValueError("import profile not applied")
            first=capture(args,d,"editor","a")
            second=capture(args,d,"editor","b")
            aa=compare_pngs(first,second,960,540)
            if not exact(aa):
                raise ValueError("profile A/A unstable")
            result["routes"][name]={"status":"MEASURED","aa":aa,
                "historical":compare_pngs(historical/"capture.png",first,960,540),
                "authored":compare_pngs(authored_png,first,960,540),"params":actual}
            if digest(d/"asset.glb")!=sha:
                raise ValueError("profile GLB mutated")
        except Exception as exc:
            result["routes"][name]={"status":"INCONCLUSIVE","error":str(exc)}
    if digest(source)!=sha:
        raise ValueError("original source mutated")
    h_control=result["routes"]["historical_control"]
    a_control=result["routes"]["authored_control"]
    result["controls_match"]=(
        h_control["status"]=="MEASURED" and exact(h_control["historical"])
        and a_control["status"]=="MEASURED" and exact(a_control["authored"]))
    if not result["controls_match"] or any(r["status"]!="MEASURED" for r in result["routes"].values()):
        result["status"]="INCONCLUSIVE"
    (out/"report.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
