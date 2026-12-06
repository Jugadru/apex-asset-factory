"""Native AO bake on a qualified current mesh, independent coverage oracle."""
import sys
import json
import hashlib
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from connected_uv2_bake_blender import RES,require,digest,setup,interior_mask

def main():
    source,out,triangles=sys.argv[sys.argv.index("--")+1:]
    source=Path(source);out=Path(out);out.mkdir()
    sha=digest(source)
    mesh,materials,uv2,count=setup(source)
    require(count==int(triangles),"AO source triangle drift")
    interior=interior_mask(mesh.data,uv2)
    scene=bpy.context.scene
    scene.cycles.samples=8
    scene.cycles.seed=2026
    scene.cycles.use_adaptive_sampling=False
    # Fixed physical radius in metres; an experimental vehicle-scale contact AO.
    radius=.25
    im=bpy.data.images.new("APEX_AO",width=RES,height=RES,alpha=True)
    im.colorspace_settings.name="Non-Color"
    for mat in materials:
        tree=mat.node_tree
        output=next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        ao=tree.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples=8
        ao.inputs["Distance"].default_value=radius
        ao.only_local=False
        emission=tree.nodes.new("ShaderNodeEmission")
        tree.links.new(ao.outputs["AO"],emission.inputs["Color"])
        tree.links.new(emission.outputs[0],output.inputs["Surface"])
        target=tree.nodes.new("ShaderNodeTexImage");target.image=im
        tree.nodes.active=target;target.select=True
    result=bpy.ops.object.bake(type="EMIT",uv_layer=uv2,margin=2,use_clear=True)
    require("FINISHED" in result,"AO native bake failed")
    pixels=np.empty(RES*RES*4,np.float32);im.pixels.foreach_get(pixels)
    samples=pixels.reshape(RES,RES,4)[interior]
    require(np.isfinite(pixels).all() and samples.size>0 and np.all(samples>=-1e-5) and np.all(samples<=1.00001),"AO finite range")
    require(np.all(samples[:,3]>.5),"AO missing interior")
    rgb=samples[:,:3]
    require(float(np.max(np.abs(rgb-rgb[:,0:1])))<=1e-5,"AO not grayscale")
    require(float(rgb.max()-rgb.min())>.01,"AO lacks contact contrast")
    path=out/"ao.png";im.filepath_raw=str(path);im.file_format="PNG";im.save()
    check=bpy.data.images.load(str(path),check_existing=False)
    try:require(tuple(check.size)==(RES,RES),"AO PNG dimensions")
    finally:bpy.data.images.remove(check)
    require(digest(source)==sha,"AO source mutated")
    receipt={"status":"PASS","source_sha256":sha,"triangles":count,"resolution":RES,
             "radius_m":radius,"cycles_samples":8,"ao_node_samples":8,"interior_pixels":int(interior.sum()),
             "missing_interior":int(np.count_nonzero(samples[:,3]<=.5)),"min":float(rgb.min()),
             "max":float(rgb.max()),"mean":float(rgb.mean()),"raw_sha256":hashlib.sha256(pixels.tobytes()).hexdigest(),
             "png_sha256":digest(path),"png_bytes":path.stat().st_size,"scope":"native contact AO; not lighting equivalence"}
    (out/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,allow_nan=False))
    print("APEX_CURRENT_AO "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
