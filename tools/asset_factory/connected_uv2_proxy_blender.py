"""Read-only evaluation of proxy normal PNG against the untouched runtime mesh."""
import json
from pathlib import Path
import sys
import hashlib
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from connected_uv2_bake_blender import RES,setup,interior_mask,require,digest
from connected_uv2_normal_diagnose import interior_weights
from connected_uv2_proxy_math import transfer,decode,angle,blend,sample_repeat

def image_array(image):
    require(image.colorspace_settings.name=="Non-Color","normal image data space")
    w,h=image.size
    require(0<w<=4096 and 0<h<=4096,"image size")
    arr=np.empty(w*h*4,dtype=np.float32)
    image.pixels.foreach_get(arr)
    require(np.isfinite(arr).all(),"nonfinite image")
    return arr.reshape(h,w,4)

def load_png(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        im.colorspace_settings.name="Non-Color"
        require(tuple(im.size)==(RES,RES),"normal PNG resolution")
        return image_array(im)
    finally:bpy.data.images.remove(im)

def main():
    source,baseline_png,proxy_png,receipt_path,output=sys.argv[sys.argv.index("--")+1:]
    source,baseline_png,proxy_png,receipt_path,output=map(Path,(source,baseline_png,proxy_png,receipt_path,output))
    hashes={str(p):digest(p) for p in (source,baseline_png,proxy_png,receipt_path)}
    receipt=json.loads(receipt_path.read_text())
    require(receipt["source_sha256"]==hashes[str(source)],"original receipt provenance")
    audit=receipt["normal"]["hemisphere_audit"]
    require(audit["localized"]==audit["negative_z_pixels"]>0 and not audit["examples_truncated"],"incomplete original defect ownership")
    low,materials,uv2,count=setup(source)
    require(count==receipt["triangles"],"original geometry count")
    mask=interior_mask(low.data,uv2)
    left,right=load_png(baseline_png),load_png(proxy_png)
    require(digest(baseline_png)==receipt["normal"]["png_sha256"],"baseline PNG drift")
    changed=np.any(left!=right,axis=2)
    bad=mask & (left[:,:,2]<.5)
    require(int(bad.sum())==audit["negative_z_pixels"],"negative texel count drift")
    faces={r["owners"][0]["polygon"]:r["owners"][0]["uv2_px"] for r in audit["records"]}
    affected=np.zeros_like(mask)
    for tri in faces.values():
        lo=np.maximum(0,np.floor(np.min(tri,axis=0)).astype(int))
        hi=np.minimum(RES-1,np.ceil(np.max(tri,axis=0)).astype(int))
        for y in range(lo[1],hi[1]+1):
            for x in range(lo[0],hi[0]+1):
                if interior_weights((x+.5,y+.5),tri) is not None:affected[y,x]=True
    require(not np.any(bad & ~affected),"defect outside affected faces")
    maps={}
    for mat in materials:
        bs=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        n=bs.inputs["Normal"].links[0].from_node
        im=n.inputs["Color"].links[0].from_node
        require(n.type=="NORMAL_MAP" and n.space=="TANGENT" and n.inputs["Strength"].default_value==1 and im.type=="TEX_IMAGE" and im.interpolation=="Linear" and im.extension=="REPEAT","unsupported analytical source normal")
        maps[mat.name]=image_array(im.image)
    records=[]
    for r in audit["records"]:
        x,y=r["xy"]
        owner=r["owners"][0]
        require(bool(bad[y,x]),"receipt sample not defective")
        rgb=sample_repeat(maps[owner["material"]],blend(owner["uv0"],owner["barycentric"]))
        expected=transfer(owner,rgb)
        before=angle(decode(left[y,x]),expected)
        after=angle(decode(right[y,x]),expected)
        records.append({"xy":[x,y],"polygon":owner["polygon"],"source_normal_rgb":rgb,
                        "expected_target":expected,"baseline_angle_error_deg":before,
                        "proxy_angle_error_deg":after,"improved":after<before})
    negative=int(np.count_nonzero(mask & (right[:,:,2]<.5)))
    outside=int(np.count_nonzero(mask & ~affected & changed))
    improved=sum(r["improved"] for r in records)
    require(hashes=={str(p):digest(p) for p in (source,baseline_png,proxy_png,receipt_path)},"diagnostic input changed")
    result={"status":"PASS" if negative==outside==0 and improved==len(records) else "FAIL",
        "original_glb_sha256":hashes[str(source)],"proxy_normal_png_sha256":hashes[str(proxy_png)],
        "triangles":count,"interior_pixels":int(mask.sum()),"negative_after":negative,
        "affected_face_interior_pixels":int((mask&affected).sum()),
        "changed_unaffected_interior_pixels":outside,"changed_outside_interior_pixels":int((~mask&changed).sum()),
        "improved_samples":improved,"samples":len(records),
        "max_proxy_angle_error_deg":max(r["proxy_angle_error_deg"] for r in records),
        "min_baseline_angle_error_deg":min(r["baseline_angle_error_deg"] for r in records),
        "records":records,"runtime_mesh":"ORIGINAL_UNMODIFIED","runtime_normal_fidelity":"NOT_RUN",
        "promotion":"BLOCKED","oracle":"interpolated orthonormal Mikk frames and base-mip bilinear source image; diagnostic only"}
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("APEX_BAKE_PROXY "+json.dumps(result,sort_keys=True),flush=True)

if __name__=="__main__":main()
