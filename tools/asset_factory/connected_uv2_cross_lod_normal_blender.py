"""Third-stage normal transport and chart-safe texture pyramid."""
import json
import sys
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_cross_lod_texels_blender import (RES,load_uv,pair,project_part,
    read_map,sample,save_map,raster)
from asset_factory.connected_uv2_cross_lod_normal_frames import basis,transport,controls as frame_controls
from asset_factory.connected_uv2_frame_audit import blender_comparison
from asset_factory.connected_uv2_exact_mikk import frames
from asset_factory.connected_uv2_chart_mips import chart_ids,padding_plan,pad,mip_step,controls as mip_controls
from asset_factory.connected_uv2_mip_footprints import audit_pyramid,controls as footprint_controls
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require

def save_level(out,name,data):
    h,w=data.shape[:2]
    im=bpy.data.images.new(name,width=w,height=h,alpha=True)
    try:
        im.colorspace_settings.name="sRGB" if name=="albedo" else "Non-Color"
        im.pixels.foreach_set(data.ravel())
        im.filepath_raw=str(out/(name+".png"));im.file_format="PNG";im.save()
        return {"sha256":digest(out/(name+".png")),"size":[w,h]}
    finally:bpy.data.images.remove(im)

def main():
    frame_controls();mip_controls();footprint_controls()
    print("APEX_NORMAL_MIP_CONTROLS PASS",flush=True)
    src,dst,normal_path,scalar_dir,library,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    out.mkdir();a,b=load_uv(src),load_uv(dst);keys=pair(a,b)
    prior=json.loads((scalar_dir/"receipt.json").read_text())
    hashes=[digest(src),digest(dst)]
    require(prior["status"]=="PASS" and prior["source_target_hashes"]==hashes,"unqualified scalar correspondence")
    normal_image=read_map(normal_path,False)
    owner=np.zeros((RES,RES),bool);interior=owner.copy()
    uv_map=np.full((RES,RES,2),np.nan,np.float32)
    normal=np.zeros((RES,RES,4),np.float32)
    errors=np.zeros((RES,RES),np.float32);negative=owner.copy()
    labels=np.zeros((RES,RES),np.int32);offset=0;rows=[];frame_audit=[]
    for k in keys:
        h,l=a["parts"][k],b["parts"][k]
        hf,lf=frames(h,library),frames(l,library)
        frame_audit.append({"component":list(k),"source":blender_comparison(h,hf),"target":blender_comparison(l,lf)})
        charts=chart_ids(l)
        def callback(fi,y,x,weights,source_faces,source_weights,uv):
            if not len(x):return
            data,ok=sample(normal_image,uv)
            require(ok.all(),"missing source normal taps")
            sb=basis(hf[source_faces],source_weights)
            tb=basis(np.broadcast_to(lf[fi],(len(x),3,3,3)),weights)
            rgb,err,neg=transport(sb,tb,data[:,:3])
            normal[y,x,:3]=rgb;normal[y,x,3]=1
            errors[y,x]=err;negative[y,x]=neg
            labels[y,x]=offset+charts[fi]
        others=lambda asset:[(j[1],v) for j,v in asset["parts"].items() if j[0]==k[0] and j!=k]
        row=project_part(k,h,l,others(a),others(b),owner,uv_map,interior,callback)
        rows.append(row);offset+=max(charts)
    require(rows==prior["components"],"normal correspondence differs from scalar qualification")
    require(np.array_equal(owner,labels>0) and np.array_equal(owner,normal[:,:,3]>.5),"normal coverage failure")
    require(int(owner.sum())==prior["texels"],"normal texel accounting")
    normal_receipt=save_map(out,"normal",normal)
    neg_count=int(negative.sum())
    result={"status":"FAIL","source_target_hashes":hashes,"normal_source_sha256":digest(normal_path),
            "frame_backend":"reference-mikktspace-3e895b4","normal":normal_receipt,"texels":int(owner.sum()),"negative_z":neg_count,
            "negative_z_interior":int((negative&interior).sum()),"max_roundtrip_deg":float(errors[owner].max()),
            "p95_roundtrip_deg":float(np.percentile(errors[owner],95)),
            "blender_frame_audit":frame_audit,"chart_count":offset,"padding":"NOT_RUN","mipmaps":"NOT_RUN","promotion":"BLOCKED"}
    # Signed vectors below the target hemisphere cannot be silently encoded
    # into Godot's standard positive-Z RG normal decode.
    if not neg_count and result["max_roundtrip_deg"]<=1.5:
        dest,sy,sx,stats=padding_plan(labels)
        footprint=audit_pyramid(labels,dest)
        # Candidate radius 4: measured only, never replace radius 2 for existing gate.
        alt,alt_y,alt_x,alt_stats=padding_plan(labels,radius=4)
        alternative=audit_pyramid(labels,alt)
        del alt,alt_y,alt_x
        result["filter_footprints"]={"status":"MEASURED","radius2":footprint,"radius4":alternative,
            "radius4_padding":alt_stats,"runtime_qualification":"NOT_RUN"}
        padded=out/"padded";padded.mkdir()
        result["padding"]=stats|{"status":"PASS","channels":{}}
        result["mipmaps"]={"status":"MEASURED","channels":{},"runtime_safe_levels":"NOT_QUALIFIED"}
        for channel in ("albedo","roughness","metallic","ao","normal"):
            if channel=="normal":image=normal
            else:
                path=scalar_dir/(channel+".png")
                require(digest(path)==prior["channels"][channel]["sha256"],"scalar map provenance")
                image=read_map(path,channel=="albedo")
            image=pad(image,labels,dest,sy,sx)
            result["padding"]["channels"][channel]=save_level(padded,channel,image)
            lab=dest;chain=[]
            for level in range(1,12):
                image,lab,stat=mip_step(image,lab,channel=="normal")
                loc=out/f"mip{level}";loc.mkdir(exist_ok=True)
                chain.append({"level":level,**stat,**save_level(loc,channel,image)})
            result["mipmaps"]["channels"][channel]=chain
        result["status"]="PASS"
    require(hashes==[digest(src),digest(dst)],"normal mesh provenance changed")
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_CROSS_LOD_NORMAL "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
