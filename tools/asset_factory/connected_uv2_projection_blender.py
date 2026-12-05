"""Selected-to-active projection on independent synthetic analytic geometry."""
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from connected_uv2_projection_math import RES,SLOPES,MAX_ANGLE_DEG,expected
from connected_uv2_bake_blender import require,digest

def plane(name,n,extent,slope,z,offset):
    vertices=[(offset+extent*(2*i/n-1),extent*(2*j/n-1),
              z+slope*(offset+extent*(2*i/n-1))) for j in range(n+1) for i in range(n+1)]
    faces=[]
    for j in range(n):
        for i in range(n):
            a=j*(n+1)+i
            b=a+1
            c=a+n+2
            d=a+n+1
            faces.extend(((a,b,c),(a,c,d)))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    uv=mesh.uv_layers.new(name="APEX_projection")
    for loop in mesh.loops:
        x,y,_=vertices[loop.vertex_index]
        uv.data[loop.index].uv=(.5+.375*(x-offset)/extent,.5+.375*y/extent)
    uv.active_render=True
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mesh.materials.append(mat)
    return ob,mat

def fingerprint(ob):
    mesh=ob.data
    obj={"vertices":[tuple(v.co) for v in mesh.vertices],
         "indices":[list(p.vertices) for p in mesh.polygons],
         "normals":[tuple(n.vector) for n in mesh.corner_normals],
         "uv":[tuple(v.uv) for v in mesh.uv_layers[0].data],
         "world":[list(r) for r in ob.matrix_world]}
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()

def bake(low,high,low_mat,high_mat,kind,folder):
    image=bpy.data.images.new("APEX_"+kind,width=RES,height=RES,alpha=True)
    image.colorspace_settings.name="Non-Color"
    nodes=low_mat.node_tree.nodes
    target=nodes.new("ShaderNodeTexImage")
    target.image=image
    nodes.active=target
    target.select=True
    tree=high_mat.node_tree
    output=next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL")
    bs=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
    emit=None
    if kind=="coverage":
        emit=tree.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value=(1,1,1,1)
        tree.links.new(emit.outputs[0],output.inputs["Surface"])
    try:
        bpy.ops.object.select_all(action="DESELECT")
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active=low
        result=bpy.ops.object.bake(type="EMIT" if kind=="coverage" else "NORMAL",
            use_selected_to_active=True,use_cage=False,cage_extrusion=.55,max_ray_distance=1.2,
            uv_layer="APEX_projection",normal_space="TANGENT",
            normal_r="POS_X",normal_g="POS_Y",normal_b="POS_Z",
            margin=0,use_clear=True)
        require("FINISHED" in result,"native selected-to-active bake failed")
        pixels=np.empty(RES*RES*4,dtype=np.float32)
        image.pixels.foreach_get(pixels)
        require(np.isfinite(pixels).all() and pixels.min()>=-1e-5 and pixels.max()<=1.00001,"invalid projection pixels")
        path=folder/(kind+".png")
        require(not path.exists(),"projection output exists")
        image.filepath_raw=str(path)
        image.file_format="PNG"
        image.save()
        read=bpy.data.images.load(str(path),check_existing=False)
        try:
            read.colorspace_settings.name="Non-Color"
            require(tuple(read.size)==(RES,RES),"projected PNG resolution")
            back=np.empty_like(pixels)
            read.pixels.foreach_get(back)
            require(np.isfinite(back).all(),"invalid projected PNG")
            delta=float(np.abs(back-pixels).max())
            require(delta<=1/255+1e-6,"projection PNG readback drift")
        finally:bpy.data.images.remove(read)
        return pixels.reshape(RES,RES,4),{"raw_sha256":hashlib.sha256(pixels.tobytes()).hexdigest(),
            "png_sha256":digest(path),"png_bytes":path.stat().st_size,"png_readback_delta":delta}
    finally:
        nodes.remove(target)
        if emit is not None:
            tree.nodes.remove(emit)
            tree.links.new(bs.outputs["BSDF"],output.inputs["Surface"])
        bpy.data.images.remove(image)

def fixture(folder,slope,partial=False):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    low,lmat=plane("target",1,.5,0.,0.,0.)
    high,hmat=plane("source",8,.75,slope,.25,.75 if partial else 0.)
    bpy.context.view_layer.update()
    before={o.name:fingerprint(o) for o in (low,high)}
    grid=(np.arange(RES)+.5)/RES
    u,v=np.meshgrid(grid,grid)
    interior=(u>.125+.25/RES)&(u<.875-.25/RES)&(v>.125+.25/RES)&(v<.875-.25/RES)
    folder.mkdir()
    rgba,coverage=bake(low,high,lmat,hmat,"coverage",folder)
    white=np.min(rgba[:,:,:3],axis=2)>.5
    count=int(interior.sum())
    missing=int(np.count_nonzero(interior & ~white))
    coverage.update(interior_pixels=count,missing_interior_pixels=missing,
                    covered_interior_pixels=count-missing)
    if partial:
        # Source starts at x=0; the target left half is deliberately missed.
        left=interior & (u<.49)
        right=interior & (u>.51)
        require(np.count_nonzero(left & white)==0 and np.count_nonzero(right & ~white)==0,
                "partial-projection negative control not discriminated")
        require(0<missing<count,"partial projection must be rejected")
        normal={"status":"NOT_RUN"}
    else:
        require(missing==0,"projected coverage missing interior")
        rgba,normal=bake(low,high,lmat,hmat,"normal",folder)
        sample=rgba[interior]
        require(float(sample[:,3].min())>.5,"projected normal missing alpha")
        vec=sample[:,:3]*2.-1.
        length=np.linalg.norm(vec,axis=1)
        require(float(length.min())>0,"zero projected normal")
        unit=vec/length[:,None]
        err=np.degrees(np.arccos(np.clip(unit@np.asarray(expected(slope)), -1,1)))
        normal.update(status="PASS",expected_normal=expected(slope),max_angle_error_deg=float(err.max()),
                      mean_angle_error_deg=float(err.mean()),p95_angle_error_deg=float(np.percentile(err,95)),
                      negative_z_pixels=int(np.count_nonzero(unit[:,2]<0)))
        require(normal["negative_z_pixels"]==0 and normal["max_angle_error_deg"]<=MAX_ANGLE_DEG,
                "analytic projection angular error: "+str(normal["max_angle_error_deg"]))
    require(before=={o.name:fingerprint(o) for o in (low,high)},"projection changed geometry")
    return {"status":"PASS","source_triangles":len(high.data.polygons),"target_triangles":len(low.data.polygons),
            "slope":slope,"partial":partial,"geometry_sha256":before,"coverage":coverage,"normal":normal}

def main():
    out=Path(sys.argv[sys.argv.index("--")+1])
    out.mkdir()
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=1
    scene.cycles.use_denoising=False
    rows={name:fixture(out/name,slope) for name,slope in zip(("flat","positive","negative"),SLOPES)}
    rows["partial"]=fixture(out/"partial",0.,True)
    require(rows["positive"]["normal"]["raw_sha256"]!=rows["negative"]["normal"]["raw_sha256"],"slope sign not distinguished")
    receipt={"status":"PASS","resolution":RES,"max_angle_gate_deg":MAX_ANGLE_DEG,
             "fixtures":rows,"vehicle_projection":"NOT_RUN","promotion":"BLOCKED"}
    (out/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,allow_nan=False))
    print("APEX_PROJECTION_FIXTURE "+json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
