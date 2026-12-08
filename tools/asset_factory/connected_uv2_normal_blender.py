"""Self normal transfer with independent coverage and flat-normal control."""
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from connected_uv2_bake_blender import RES,require,digest,setup,interior_mask,bake_channel

def normal_bake(materials,uv2,output,interior,flat,diagnostic_mesh=None):
    name="normal-flat" if flat else "normal-self"
    image=bpy.data.images.new("APEX_"+name,width=RES,height=RES,alpha=True)
    image.colorspace_settings.name="Non-Color"
    saved=[]
    for mat in materials:
        tree=mat.node_tree
        bs=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
        socket=bs.inputs["Normal"]
        require(socket.is_linked,"missing normal source")
        source=socket.links[0].from_socket
        require(source.node.type=="NORMAL_MAP" and source.node.space=="TANGENT","unsupported normal source")
        if flat:tree.links.remove(socket.links[0])
        target=tree.nodes.new("ShaderNodeTexImage")
        target.image=image
        tree.nodes.active=target
        target.select=True
        saved.append((tree,socket,source,target))
    try:
        result=bpy.ops.object.bake(type="NORMAL",normal_space="TANGENT",uv_layer=uv2,
            use_selected_to_active=False,margin=2,use_clear=True,
            normal_r="POS_X",normal_g="POS_Y",normal_b="POS_Z")
        require("FINISHED" in result,"normal bake failed")
        pixels=np.empty(RES*RES*4,dtype=np.float32)
        image.pixels.foreach_get(pixels)
        require(np.isfinite(pixels).all(),"nonfinite normal data")
        samples=pixels.reshape(RES,RES,4)[interior]
        require(samples.size>0 and np.all(samples>=-1e-5) and np.all(samples<=1.00001),"invalid normal samples")
        require(float(samples[:,3].min())>.5,"missing normal interior alpha")
        vectors=samples[:,:3]*2.-1.
        lengths=np.linalg.norm(vectors,axis=1)
        require(float(lengths.min())>0,"zero decoded normal")
        unit=vectors/lengths[:,None]
        angle=np.degrees(np.arccos(np.clip(unit[:,2],-1.,1.)))
        info={"interior_pixels":int(interior.sum()),"min_alpha":float(samples[:,3].min()),
              "length_min":float(lengths.min()),"length_max":float(lengths.max()),
              "mean_flat_angle_deg":float(angle.mean()),"p95_flat_angle_deg":float(np.percentile(angle,95)),
              "max_flat_angle_deg":float(angle.max()),"negative_z_pixels":int(np.count_nonzero(unit[:,2]<0)),
              "raw_sha256":hashlib.sha256(pixels.tobytes()).hexdigest(),
              "interior_sha256":hashlib.sha256(samples.tobytes()).hexdigest()}
        if diagnostic_mesh is not None and not flat:
            from connected_uv2_normal_diagnose import diagnose
            info["hemisphere_audit"]=diagnose(diagnostic_mesh,diagnostic_mesh.uv_layers[0].name,
                uv2,pixels.reshape(RES,RES,4),interior,RES)
        path=output/(name+".png")
        image.filepath_raw=str(path)
        image.file_format="PNG"
        image.save()
        check=bpy.data.images.load(str(path),check_existing=False)
        try:
            check.colorspace_settings.name="Non-Color"
            require(tuple(check.size)==(RES,RES),"normal PNG size")
            readback=np.empty(RES*RES*4,dtype=np.float32)
            check.pixels.foreach_get(readback)
            require(np.isfinite(readback).all(),"nonfinite normal PNG readback")
            delta=np.abs(readback.reshape(RES,RES,4)[interior]-samples)
            info["png_readback_max_abs_delta"]=float(delta.max())
            require(info["png_readback_max_abs_delta"]<=1/255+1e-6,"normal PNG readback drift")
        finally:bpy.data.images.remove(check)
        info["png_sha256"]=digest(path)
        info["png_bytes"]=path.stat().st_size
        return info
    finally:
        for tree,socket,source,target in saved:
            tree.nodes.remove(target)
            if flat:tree.links.new(source,socket)
        bpy.data.images.remove(image)

def main():
    source,output,expected,*options=sys.argv[sys.argv.index("--")+1:]
    require(options in ([],["--diagnose"],["--winding-probe"]),"unsupported normal options")
    source=Path(source);output=Path(output);output.mkdir()
    sha=digest(source)
    low,materials,uv2,count=setup(source)
    require(count==int(expected),"source triangle drift")
    uv0=low.data.uv_layers[0].name
    require(uv0!=uv2,"normal UV channels aliased")
    for material in materials:
        bs=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        require(bs.inputs["Normal"].is_linked,"missing normal map")
        node=bs.inputs["Normal"].links[0].from_node
        require(node.type=="NORMAL_MAP" and node.space=="TANGENT","invalid normal map")
        require(node.inputs["Color"].is_linked,"missing normal image")
        image=node.inputs["Color"].links[0].from_node
        require(image.type=="TEX_IMAGE" and image.image.colorspace_settings.name=="Non-Color","invalid normal data space")
        node.uv_map=uv0
    # Source nodes explicitly use UV0; target tangent basis uses UV2.
    low.data.uv_layers.active=low.data.uv_layers[uv2]
    low.data.uv_layers[uv2].active_render=True
    interior=interior_mask(low.data,uv2)
    coverage=bake_channel(materials,uv2,"coverage",output,interior)
    flat=normal_bake(materials,uv2,output,interior,True)
    actual=normal_bake(materials,uv2,output,interior,False,low.data if options else None)
    require(flat["interior_sha256"]!=actual["interior_sha256"],"normal detail identical to flat control")
    require(digest(source)==sha,"source changed")
    receipt={"status":"PASS","source_sha256":sha,"triangles":count,"resolution":RES,
             "coverage":coverage,"flat":flat,"normal":actual,"target_uv":uv2,"source_uv":uv0,
             "normal_fidelity":"MEASURED_CONTROL_ONLY","projected_normal":"NOT_RUN","promotion":"BLOCKED"}
    if options==["--winding-probe"]:
        from connected_uv2_normal_winding import run_probe
        receipt["winding_probe"]=run_probe(low,materials,uv0,uv2,output,interior,actual,normal_bake,interior_mask)
    (output/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    print("APEX_UV2_NORMAL "+json.dumps(receipt,sort_keys=True),flush=True)

if __name__=="__main__":main()
