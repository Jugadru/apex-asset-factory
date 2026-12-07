"""Compare reconstructed Blender corner frames against exact Mikk on serialized data.
Diagnostic only; never replace input normals or waive gates."""
import bpy
import numpy as np

def blender_comparison(part,reference):
    mesh=bpy.data.meshes.new("AGL_frame_audit")
    try:
        mesh.from_pydata(part["positions"],[],part["faces"]);mesh.update()
        uv=mesh.uv_layers.new(name="UV2")
        ids=[i for f in part["faces"] for i in f]
        if [l.vertex_index for l in mesh.loops]!=ids:raise ValueError("frame audit corner order")
        for poly in mesh.polygons:poly.use_smooth=True
        mesh.normals_split_custom_set([part["normals"][i] for i in ids])
        for i,v in enumerate(ids):uv.data[i].uv=part["uv2"][v]
        mesh.update();mesh.calc_tangents(uvmap=uv.name)
        n=np.asarray([tuple(x.vector) for x in mesh.corner_normals],np.float64)
        t=np.asarray([tuple(x.tangent) for x in mesh.loops],np.float64)
        s=np.asarray([x.bitangent_sign for x in mesh.loops],np.float64)
        ref=reference.reshape(-1,3,3);rn=ref[:,:,2];rt=ref[:,:,0];rb=ref[:,:,1]
        def angle(a,b):
            d=np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1)
            if not np.isfinite(d).all() or np.any(d<=1e-8):raise ValueError("invalid frame audit vector")
            return np.degrees(np.arccos(np.clip(np.sum(a*b,axis=1)/d,-1,1)))
        b=np.cross(n,t)*s[:,None]
        return {"corners":len(ids),"normal_max_deg":float(angle(n,rn).max()),
            "normal_drift_corners":int(np.count_nonzero(~np.all(np.isclose(n,rn,atol=2e-4),axis=1))),
            "tangent_max_deg":float(angle(t,rt).max()),"bitangent_max_deg":float(angle(b,rb).max()),
            "scope":"Blender reconstructed versus direct serialized, same UV2 and triangle order"}
    finally:bpy.data.meshes.remove(mesh)
