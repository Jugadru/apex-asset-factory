"""MikkTSpace corner frames and signed normal transport in component-local space."""
import bpy
import numpy as np
from asset_factory.legacy_authored_chain import require

def frames(part):
    # Use the exact serialized triangle winding, authored corner normals and
    # Blender UV convention (UV2 already has glTF V flipped by load_uv).
    mesh=bpy.data.meshes.new("APEX_transfer_frames")
    try:
        mesh.from_pydata(part["positions"],[],part["faces"]);mesh.update()
        uv=mesh.uv_layers.new(name="UV2")
        corners=[i for f in part["faces"] for i in f]
        require([l.vertex_index for l in mesh.loops]==corners,"Mikk corner order drift")
        for poly in mesh.polygons:poly.use_smooth=True
        mesh.normals_split_custom_set([part["normals"][i] for i in corners])
        for i,v in enumerate(corners):uv.data[i].uv=part["uv2"][v]
        mesh.update();mesh.calc_tangents(uvmap=uv.name)
        n=np.asarray([tuple(x.vector) for x in mesh.corner_normals],np.float64)
        t=np.asarray([tuple(x.tangent) for x in mesh.loops],np.float64)
        sign=np.asarray([x.bitangent_sign for x in mesh.loops],np.float64)
        authored=np.asarray([part["normals"][i] for i in corners],np.float64)
        # Keep the original gate exactly; record actionable diagnostics before rejecting.
        close=np.isclose(n,authored,atol=2e-4)
        if not np.all(close):
            delta=np.abs(n-authored)
            bad=np.flatnonzero(~np.all(close,axis=1))
            worst=int(np.unravel_index(np.argmax(delta),delta.shape)[0])
            lengths=np.linalg.norm(authored,axis=1)
            actual_lengths=np.linalg.norm(n,axis=1)
            denom=lengths*actual_lengths
            angles=np.full(len(n),np.nan)
            valid=np.isfinite(denom)&(denom>1e-8)
            angles[valid]=np.degrees(np.arccos(np.clip(
                np.sum(n[valid]*authored[valid],axis=1)/denom[valid],-1,1)))
            import json
            print("APEX_AUTHORED_NORMAL_DRIFT "+json.dumps({
                "corners":len(corners),"failed_corners":int(len(bad)),
                "worst_corner":worst,"vertex":int(corners[worst]),
                "face":worst//3,"max_component_error":float(delta.max()),
                "max_angle_deg":float(np.nanmax(angles)) if valid.any() else None,
                "authored_normal":authored[worst].tolist(),"blender_normal":n[worst].tolist(),
                "authored_length_min":float(lengths.min()),"authored_length_max":float(lengths.max()),
                "promotion":"BLOCKED"},sort_keys=True),flush=True)
        require(np.allclose(n,authored,atol=2e-4),"authored normal drift")
        require(np.isfinite(t).all() and np.max(abs(np.linalg.norm(t,axis=1)-1))<.002 and
                np.max(abs(np.sum(n*t,axis=1)))<.002 and np.all(abs(sign)==1),"invalid Mikk frames")
        b=np.cross(n,t)*sign[:,None]
        return np.stack((t,b,n),axis=-1).reshape(-1,3,3,3)
    finally:bpy.data.meshes.remove(mesh)

def normalize(v):
    length=np.linalg.norm(v,axis=-1,keepdims=True)
    require(np.isfinite(length).all() and np.all(length>1e-8),"collapsed normal vector")
    return v/length

def basis(corners,weights):
    # Mikk interpolates each basis column. Preserve that linear frame;
    # do not silently replace it with a different orthonormalized convention.
    return np.einsum("ni,nijk->njk",weights,corners)

def transport(source,target,encoded):
    decoded=normalize(encoded*2.-1.)
    local=normalize(np.einsum("nij,nj->ni",source,decoded))
    determinant=np.linalg.det(target)
    require(np.isfinite(determinant).all() and np.all(abs(determinant)>1e-6),"singular target tangent frame")
    transformed=normalize(np.linalg.solve(target,local[...,None])[...,0])
    # Independent round trip, including actual 8-bit quantization.
    stored=np.rint(np.clip(transformed*.5+.5,0,1)*255)/255
    restored=normalize(np.einsum("nij,nj->ni",target,stored*2.-1.))
    error=np.degrees(np.arccos(np.clip(np.sum(restored*local,axis=1),-1,1)))
    return transformed*.5+.5,error,transformed[:,2]<0

def controls():
    identity=np.eye(3)[None,:,:]
    # +90 degree rotation in the tangent plane, and a mirrored UV basis.
    rotated=np.array([[[0,-1,0],[1,0,0],[0,0,1]]],dtype=float)
    mirrored=np.diag([1,-1,1])[None,:,:]
    encoded=np.array([[.8,.5,.9]])
    a,err,negative=transport(identity,rotated,encoded)
    require(np.allclose(a,[[.5,.2,.9]],atol=1e-7) and not negative.any() and err.max()<1,"rotated frame control")
    a,_,_=transport(identity,mirrored,np.array([[.5,.8,.9]]))
    require(np.allclose(a,[[.5,.2,.9]],atol=1e-7),"mirrored frame control")
    flipped=np.diag([1,-1,-1])[None,:,:]
    _,_,negative=transport(identity,flipped,encoded)
    require(negative.all(),"negative hemisphere must be reported")
    try:transport(identity,np.zeros((1,3,3)),encoded)
    except ValueError:pass
    else:raise ValueError("singular frame control failed")
