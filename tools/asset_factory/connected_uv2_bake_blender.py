"""Native CPU UV2 texture-transfer experiment, not final PBR approval."""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np

RES=2048
CHANNELS={"coverage":None,"albedo":"Base Color","roughness":"Roughness","metallic":"Metallic"}

def require(ok,message):
    if not ok: raise ValueError(message)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def interior_mask(mesh,uv_name):
    # Pixel-center coverage well inside each UV triangle; leave a 0.25px
    # boundary band unqualified because renderer raster edge rules differ.
    layer=mesh.uv_layers[uv_name].data
    mesh.calc_loop_triangles()
    mask=np.zeros((RES,RES),dtype=bool)
    for tri in mesh.loop_triangles:
        points=np.asarray([tuple(layer[i].uv) for i in tri.loops],dtype=np.float64)*RES
        lo=np.maximum(0,np.floor(points.min(axis=0)).astype(int))
        hi=np.minimum(RES-1,np.ceil(points.max(axis=0)).astype(int))
        require(np.all(hi>=lo),"UV2 bounds")
        x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5)
        a,b,c=points
        cross=lambda p,q: (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0])
        orientation=np.sign((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))
        require(orientation!=0,"UV2 degenerate")
        inside=np.ones(x.shape,dtype=bool)
        for p,q in ((a,b),(b,c),(c,a)):
            inside &= orientation*cross(p,q)>.25*np.linalg.norm(q-p)
        mask[lo[1]:hi[1]+1,lo[0]:hi[0]+1] |= inside
    require(mask.any(),"empty independent coverage mask")
    return mask

def setup(source):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes=[ob for ob in bpy.context.scene.objects if ob.type=="MESH"]
    require(bool(meshes),"no imported meshes")
    names=None
    count=0
    for ob in meshes:
        layers=ob.data.uv_layers
        require(len(layers)==2,"expected exactly two UV channels")
        pair=tuple(layer.name for layer in layers)
        if names is None:names=pair
        require(pair==names,"inconsistent UV names")
        ob.data.calc_loop_triangles()
        count+=len(ob.data.loop_triangles)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:ob.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.join()
    low=bpy.context.object
    low.data.calc_loop_triangles()
    require(len(low.data.loop_triangles)==count,"joined triangle drift")
    uv0,uv2=names
    low.data.uv_layers.active=low.data.uv_layers[uv2]
    low.data.uv_layers[uv0].active_render=True
    materials=list(dict.fromkeys(low.data.materials))
    require(bool(materials) and all(m is not None and m.use_nodes for m in materials),"material coverage")
    for mat in materials:
        tree=mat.node_tree
        images=[n for n in tree.nodes if n.type=="TEX_IMAGE" and n.image]
        require(bool(images),"missing source maps")
        # Never allow the bake-target active UV to select source sampling.
        uv=tree.nodes.new("ShaderNodeUVMap")
        uv.uv_map=uv0
        for node in images:
            socket=node.inputs["Vector"]
            if not socket.is_linked:tree.links.new(uv.outputs["UV"],socket)
            else:
                origin=socket.links[0].from_node
                require(origin.type=="UVMAP" and origin.uv_map in ("",uv0),"unsupported source UV mapping")
                tree.links.new(uv.outputs["UV"],socket)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=1
    scene.cycles.use_denoising=False
    return low,materials,uv2,count

def bake_channel(materials,uv2,channel,output,interior):
    image=bpy.data.images.new("APEX_"+channel,width=RES,height=RES,alpha=True)
    image.colorspace_settings.name="sRGB" if channel=="albedo" else "Non-Color"
    rewired=[]
    for mat in materials:
        tree=mat.node_tree
        bs=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
        out=next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        surface=out.inputs["Surface"]
        require(surface.is_linked and surface.links[0].from_node==bs,"unexpected material output")
        emission=tree.nodes.new("ShaderNodeEmission")
        if CHANNELS[channel] is None:
            emission.inputs["Color"].default_value=(1,1,1,1)
        else:
            socket=bs.inputs[CHANNELS[channel]]
            if socket.is_linked:tree.links.new(socket.links[0].from_socket,emission.inputs["Color"])
            elif isinstance(socket.default_value,float):
                emission.inputs["Color"].default_value=(socket.default_value,)*3+(1,)
            else:emission.inputs["Color"].default_value=socket.default_value
        tree.links.new(emission.outputs[0],surface)
        target=tree.nodes.new("ShaderNodeTexImage")
        target.image=image
        tree.nodes.active=target
        target.select=True
        rewired.append((tree,bs,surface,emission,target))
    try:
        result=bpy.ops.object.bake(type="EMIT",uv_layer=uv2,margin=0 if channel=="coverage" else 2,use_clear=True)
        require("FINISHED" in result,"native bake failed: "+channel)
        pixels=np.empty(RES*RES*4,dtype=np.float32)
        image.pixels.foreach_get(pixels)
        require(np.isfinite(pixels).all(),"nonfinite baked pixels")
        rgba=pixels.reshape(RES,RES,4)
        samples=rgba[interior]
        require(samples.size>0,"empty interior samples")
        require(np.all(samples>=-1e-5) and np.all(samples<=1.00001),"channel outside unit range")
        info={"interior_pixels":int(interior.sum()),"interior_rgb_min":float(samples[:,:3].min()),
              "interior_rgb_max":float(samples[:,:3].max()),"interior_alpha_min":float(samples[:,3].min()),
              "raw_sha256":hashlib.sha256(pixels.tobytes()).hexdigest()}
        if channel=="coverage":
            white=np.min(rgba[:,:,:3],axis=2)>.5
            info["covered_pixels"]=int(white.sum())
            info["missing_interior_pixels"]=int(np.count_nonzero(interior & ~white))
            require(info["missing_interior_pixels"]==0,"native bake misses independently predicted interior")
            require(info["covered_pixels"]<RES*RES,"coverage mask fills entire image")
        else:
            require(info["interior_alpha_min"]>.5,"channel missing interior alpha")
        path=output/(channel+".png")
        require(not path.exists(),"output exists")
        image.filepath_raw=str(path)
        image.file_format="PNG"
        image.save()
        require(path.is_file() and path.stat().st_size>0,"missing baked PNG")
        check=bpy.data.images.load(str(path),check_existing=False)
        try:
            require(tuple(check.size)==(RES,RES),"PNG readback dimensions")
        finally:bpy.data.images.remove(check)
        info["png_sha256"]=digest(path)
        info["png_bytes"]=path.stat().st_size
        return info
    finally:
        for tree,bs,surface,emission,target in rewired:
            tree.nodes.remove(emission)
            tree.nodes.remove(target)
            tree.links.new(bs.outputs["BSDF"],surface)
        bpy.data.images.remove(image)

def main():
    source,output,expected=sys.argv[sys.argv.index("--")+1:]
    source=Path(source);output=Path(output);output.mkdir()
    sha=digest(source)
    low,materials,uv2,count=setup(source)
    require(count==int(expected),"source triangle drift")
    interior=interior_mask(low.data,uv2)
    channels={channel:bake_channel(materials,uv2,channel,output,interior) for channel in CHANNELS}
    require(digest(source)==sha,"source mutated")
    receipt={"status":"PASS","source_sha256":sha,"triangles":count,"resolution":RES,
             "channels":channels,"promotion":"BLOCKED","normal":"NOT_RUN","ao":"NOT_RUN",
             "material_equivalence":"NOT_RUN"}
    (output/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    print("APEX_UV2_BAKE "+json.dumps(receipt,sort_keys=True),flush=True)

if __name__=="__main__":main()
