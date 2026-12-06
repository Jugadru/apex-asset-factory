"""Native per-texel cross-LOD projection; no arbitrary cross-material fallback.

Rasterize pixel centers in the target UV2 atlas, project in component-local
space, sample qualified LOD0 baked maps. Boundary samples are counted separately.
Unresolved pixels stay transparent, not silently replaced by self-bake data.
"""
import json
import math
import sys
from pathlib import Path
from collections import Counter
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.authored_mesh_contract import unpack,rows
from asset_factory.connected_uv2_projection_parts import inventory,pair
from asset_factory.connected_uv2_intelligent_projection_blender import (RIMS,ring_frame,radial,cabin_chart,
    cabin_anchored,curved_longitudinal,candidate)
from asset_factory.connected_uv2_specialized_extra_holdout_blender import adjacent_chart
from asset_factory.connected_uv2_projection_policy import select,RANGES,MIN_AUTHORED_DOT
from asset_factory.legacy_authored_chain import require
from asset_factory.build import digest

RES=2048
CHANNELS=("albedo","roughness","metallic","ao")

def load_uv(path):
    doc,buf=unpack(path.read_bytes())
    a=inventory(doc,buf)
    for node in doc["nodes"]:
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            key=(node["name"],doc["materials"][prim["material"]]["name"])
            part=a["parts"][key]
            uv=rows(doc,buf,prim["attributes"]["TEXCOORD_1"],2)
            part.setdefault("uv2",[]).extend((u,1-v) for u,v in uv)
    for part in a["parts"].values():
        require(len(part["uv2"])==len(part["positions"]),"UV2 vertex count")
    return a

def raster(uv):
    points=np.asarray(uv,dtype=np.float64)*RES
    lo=np.maximum(0,np.floor(points.min(axis=0)).astype(int))
    hi=np.minimum(RES-1,np.ceil(points.max(axis=0)).astype(int))
    x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5)
    a,b,c=points;u=b-a;v=c-a
    det=u[0]*v[1]-u[1]*v[0]
    require(abs(det)>1e-10,"degenerate target UV2")
    qx=x-a[0];qy=y-a[1]
    wb=(qx*v[1]-qy*v[0])/det;wc=(u[0]*qy-u[1]*qx)/det;wa=1-wb-wc
    inside=(wa>=0)&(wb>=0)&(wc>=0)
    interior=inside.copy()
    for weight,edge in ((wa,c-b),(wb,c-a),(wc,b-a)):
        interior &= weight*abs(det)>.25*np.linalg.norm(edge)
    iy,ix=np.nonzero(inside)
    return iy+lo[1],ix+lo[0],np.stack((wa[iy,ix],wb[iy,ix],wc[iy,ix]),axis=1),interior[iy,ix]

def read_map(path,color):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        im.colorspace_settings.name="sRGB" if color else "Non-Color"
        require(tuple(im.size)==(RES,RES),"LOD0 texture dimensions")
        pixels=np.empty(RES*RES*4,dtype=np.float32);im.pixels.foreach_get(pixels)
        require(np.isfinite(pixels).all(),"nonfinite source map")
        return pixels.reshape(RES,RES,4)
    finally:bpy.data.images.remove(im)

def sample(image,uv):
    # Bilinear interpolation in linear data, respecting validity of source
    # texels. Renormalize only valid taps; reject missing source neighborhoods.
    x,y=np.asarray(uv).T*RES-.5
    x=np.clip(x,0,RES-1);y=np.clip(y,0,RES-1)
    ix=x.astype(int);iy=y.astype(int);dx=x-ix;dy=y-iy
    acc=np.zeros((len(x),4),np.float32);total=np.zeros(len(x),np.float32)
    for ox,oy,w in ((0,0,(1-dx)*(1-dy)),(1,0,dx*(1-dy)),(0,1,(1-dx)*dy),(1,1,dx*dy)):
        p=image[np.minimum(iy+oy,RES-1),np.minimum(ix+ox,RES-1)]
        w=w*(p[:,3]>.5)
        acc+=p*w[:,None];total+=w
    valid=total>1e-8
    acc[valid]/=total[valid,None];acc[:,3]=valid
    return acc,valid

def save_map(output,name,data):
    im=bpy.data.images.new(name,width=RES,height=RES,alpha=True)
    try:
        im.colorspace_settings.name="sRGB" if name=="albedo" else "Non-Color"
        im.pixels.foreach_set(data.ravel())
        im.filepath_raw=str(output/(name+".png"));im.file_format="PNG";im.save()
        path=output/(name+".png")
        require(path.is_file() and path.stat().st_size>0,"missing projected map")
        return {"sha256":digest(path),"bytes":path.stat().st_size}
    finally:bpy.data.images.remove(im)

def planar_patches(high):
    # UV splits are not geometric boundaries. Merge only edge-connected,
    # coplanar faces with matching authored corner normals on the shared edge.
    faces=high["faces"];ps=high["positions"];ns=high["normals"]
    parent=list(range(len(faces)));edges={};normals=[]
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for fi,f in enumerate(faces):
        a,b,c=(ps[i] for i in f)
        normals.append((b-a).cross(c-a).normalized())
        corners=[tuple(ps[i])+tuple(ns[i]) for i in f]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            edges.setdefault(tuple(sorted((a,b))),[]).append(fi)
    for ids in edges.values():
        if len(ids)!=2:continue
        a,b=ids
        if normals[a].dot(normals[b])>=1-1e-6:
            x,y=root(a),root(b)
            if x!=y:parent[max(x,y)]=min(x,y)
    return [root(i) for i in range(len(faces))]

def oriented_recovery(tree,p,n,face_n,high,diag,patches,allowed=None):
    # A sharp low-LOD edge need not intersect the rounded high-LOD face along
    # its normal. Search actual closest points on the same component/material.
    # Keep the original distance and authored-normal limits. Favor the target
    # geometric plane only among spatially nearby admissible candidates.
    hits=[]
    for hit in tree.find_nearest_range(p,diag*RANGES[-1]):
        if allowed is not None and hit[2] not in allowed:continue
        try:c=candidate(hit,high,n,diag,"oriented_closest")
        except ValueError:continue
        if c["geometric_dot"]<0 or c["authored_dot"]<MIN_AUTHORED_DOT:continue
        alignment=float(face_n.dot(hit[1].normalized()))
        if alignment<.5:continue
        hits.append((c,alignment))
    if not hits:return {"status":"NO_CANDIDATE","candidate":None}
    near=min(c["distance_fraction"] for c,_ in hits)
    # 0.5% of the local diagonal limits orientation preference to the local
    # neighborhood, rather than choosing a remote parallel surface.
    local=[(c,a) for c,a in hits if c["distance_fraction"]<=near+RANGES[0]]
    best=max(a for _,a in local)
    representatives={}
    for c,a in local:
        if a<best-1e-5:continue
        k=patches[c["face"]]
        old=representatives.get(k)
        if old is None or (c["distance_fraction"],-c["authored_dot"],c["face"])<(old["distance_fraction"],-old["authored_dot"],old["face"]):
            representatives[k]=c
    # A nearest point on a connected planar patch is a single surface
    # projection, even when the BVH returns several incident triangles.
    # Disconnected or nonplanar contenders still go through ambiguity checks.
    return select(list(representatives.values()),RANGES[-1])

def support_plane_recovery(tree,p,n,face_n,high,diag,patches,allowed=None):
    # A removed bevel leaves the original box support plane unchanged.
    # Require the source triangle to lie on that same oriented plane.
    # Unlike a nearest-bevel tie-break, this identifies the actual face
    # being simplified and rejects a parallel face displaced in depth.
    representatives={}
    eps=diag*1e-6
    for hit in tree.find_nearest_range(p,diag*RANGES[-1]):
        fi=hit[2]
        if allowed is not None and fi not in allowed:continue
        if face_n.dot(hit[1].normalized())<1-1e-6:continue
        if any(abs(face_n.dot(high["positions"][i]-p))>eps for i in high["faces"][fi]):continue
        try:c=candidate(hit,high,n,diag,"support_plane")
        except ValueError:continue
        if c["geometric_dot"]<0 or c["authored_dot"]<MIN_AUTHORED_DOT:continue
        key=patches[fi];old=representatives.get(key)
        if old is None or (c["distance_fraction"],-c["authored_dot"],c["face"])<(old["distance_fraction"],-old["authored_dot"],old["face"]):
            representatives[key]=c
    out=select(list(representatives.values()),RANGES[-1])
    return out|{"support_patches":len(representatives)}

def cabin_allowed(high,source_chart,target_chart):
    if source_chart is None or target_chart is None:return {}
    def edges(fi):
        p=[tuple(high["positions"][i]) for i in high["faces"][fi]]
        return {tuple(sorted((a,b))) for a,b in zip(p,p[1:]+p[:1])}
    cache={i:edges(i) for i in range(len(high["faces"]))}
    out={}
    for strip in target_chart["strips"]:
        ids={i for i,_ in source_chart["strips"].get(strip,[])}
        base=set().union(*(cache[i] for i in ids))
        allowed=set(ids)
        for neighbor in ((strip-1)%16,(strip+1)%16):
            candidates={i for i,_ in source_chart["strips"].get(neighbor,[])}
            connected={i for i in candidates if cache[i]&base}
            while connected:
                boundary=set().union(*(cache[i] for i in connected))
                new={i for i in candidates if cache[i]&boundary}
                if new<=connected:break
                connected|=new
            allowed|=connected
        out[strip]=allowed
    return out

def project_part(key,h,l,others_h,others_l,owner,uv_map,interior,transport=None):
    high={**h,"positions":[Vector(p) for p in h["positions"]],"normals":[Vector(n) for n in h["normals"]]}
    hp=high["positions"];diag=float(np.linalg.norm(np.ptp(np.asarray(h["positions"]),axis=0)))
    require(diag>0,"source extent")
    tree=BVHTree.FromPolygons(hp,h["faces"],all_triangles=True,epsilon=0)
    rim=key[0] in RIMS and key[1]=="alloy"
    cabin=key[0]=="Canopy" and key[1] in ("paint","glass") and bool(others_h) and bool(others_l)
    if rim:sc,tc=ring_frame(high,diag),ring_frame(l,diag)
    elif cabin:sc,tc=cabin_chart(h,others_h),cabin_chart(l,others_l)
    else:sc=tc=None
    patches=planar_patches(high)
    cabin_faces=cabin_allowed(high,sc,tc) if cabin else {}
    rim_faces={k:set(v[0]) for k,v in sc["trees"].items()} if rim else {}
    caps=set(range(len(h["faces"])))-set(sc["charts"]) if cabin and sc is not None else None
    # Exact oriented triangle match is a vectorized fast path; only identical
    # positions AND authored normals qualify, irrespective of vertex ordering.
    def corner(part,i):return tuple(part["positions"][i])+tuple(part["normals"][i])
    exact={}
    for fi,f in enumerate(h["faces"]):
        cs=tuple(corner(h,i) for i in f)
        for shift in range(3):
            k=cs[shift:]+cs[:shift]
            exact.setdefault(k,[]).append((fi,shift,tuple(h["uv2"][f[(shift+j)%3]] for j in range(3))))
    counts=Counter();examples=[];maxdist=0.
    for fi,face in enumerate(l["faces"]):
        y,x,weights,inside=raster([l["uv2"][i] for i in face])
        # Adjacent triangles can share a pixel center exactly on their edge;
        # an interior collision is never acceptable.
        require(not np.any(inside & interior[y,x]),"overlapping interior texels")
        interior[y,x]|=inside
        free=~owner[y,x];y,x,weights,inside=y[free],x[free],weights[free],inside[free]
        owner[y,x]=True
        counts["texels"]+=len(x);counts["interior"]+=int(inside.sum())
        matches=exact.get(tuple(corner(l,i) for i in face),[])
        if matches and all(m[2]==matches[0][2] for m in matches):
            sf,shift,coords=matches[0]
            uv_map[y,x]=weights@np.asarray(coords)
            if transport is not None:
                transport(fi,y,x,weights,np.full(len(x),sf,dtype=np.int32),np.roll(weights,shift,axis=1),uv_map[y,x])
            counts["exact"]+=len(x);continue
        pos=np.asarray([l["positions"][i] for i in face]);ns=np.asarray([l["normals"][i] for i in face])
        pts=weights@pos;norms=weights@ns
        source_faces=np.full(len(x),-1,dtype=np.int32) if transport is not None else None
        source_weights=np.zeros((len(x),3),dtype=np.float64) if transport is not None else None
        face_n=Vector(pos[1]-pos[0]).cross(Vector(pos[2]-pos[0])).normalized()
        for i,(point,normal) in enumerate(zip(pts,norms)):
            p=Vector(point);n=Vector(normal).normalized()
            nearest=tree.find_nearest(p)
            hits=[]
            if nearest[0] is not None and nearest[3]<=diag*1e-6:
                raw=[(nearest,"coincident")]
            else:raw=[(tree.ray_cast(p,d,diag*RANGES[-1]),tag) for d,tag in ((n,"ray+"),(-n,"ray-"))]
            for hit,tag in raw:
                if hit[0] is None:continue
                try:c=candidate(hit,high,n,diag,tag)
                except ValueError:continue
                if c["geometric_dot"]>=0 and c["authored_dot"]>=MIN_AUTHORED_DOT:hits.append(c)
            out=select(hits,RANGES[-1])
            initial=out["status"]
            if initial!="CANDIDATE":
                counts["initial_"+initial]+=1
                try:
                    if rim:_,hits,_=radial(p,n,fi,sc,tc,high,diag)
                    elif cabin:
                        hits,_=cabin_anchored(p,n,fi,weights[i],face_n,high,sc,tc,diag,tree,curved_longitudinal)
                        if not hits:hits,_=adjacent_chart(p,n,fi,weights[i],face_n,high,sc,tc,diag)
                    else:hits=[]
                    specialized=select([c for c in hits if c["geometric_dot"]>=0],RANGES[-1])
                    if specialized["status"]=="CANDIDATE":out=specialized
                except ValueError:pass
                if out["status"]!="CANDIDATE":
                    allowed=None
                    if rim:allowed=rim_faces[tc["face_bands"][fi]]
                    elif cabin and tc is not None:
                        allowed=cabin_faces.get(tc["charts"][fi][0],set()) if fi in tc["charts"] else caps
                    alternative=oriented_recovery(tree,p,n,face_n,high,diag,patches,allowed)
                    if alternative["status"]=="CANDIDATE":out=alternative
                    elif alternative["status"]=="AMBIGUOUS":out=alternative
                    if out["status"]!="CANDIDATE" and not rim and not cabin:
                        support=support_plane_recovery(tree,p,n,face_n,high,diag,patches,allowed)
                        counts["support_plane_trials"]+=1
                        if support["status"]=="CANDIDATE":out=support
                if out["status"]=="CANDIDATE":counts["recovered_"+initial]+=1
            if out["status"]!="CANDIDATE":
                counts[out["status"]]+=1;counts["interior_unresolved"]+=int(inside[i])
                if len(examples)<16:
                    examples.append({"face":fi,"pixel":[int(x[i]),int(y[i])],"reason":out["status"],
                        "interior":bool(inside[i]),"point":tuple(p),"normal":tuple(n),"face_normal":tuple(face_n),
                        "nearest_fraction":None if nearest[0] is None else float(nearest[3])/diag,
                        "nearest_geometric_dot":None if nearest[0] is None else float(n.dot(nearest[1].normalized()))})
                continue
            c=out["candidate"];f=h["faces"][c["face"]]
            uv_map[y[i],x[i]]=np.asarray(c["barycentric"])@np.asarray([h["uv2"][j] for j in f])
            counts[c["direction"]]+=1;maxdist=max(maxdist,c["distance_fraction"])
            if transport is not None:
                source_faces[i]=c["face"];source_weights[i]=c["barycentric"]
        if transport is not None:
            ok=source_faces>=0
            transport(fi,y[ok],x[ok],weights[ok],source_faces[ok],source_weights[ok],uv_map[y[ok],x[ok]])
    return {"component":key[0],"material":key[1],"counts":dict(counts),"max_distance_fraction":maxdist,"examples":examples}

def controls():
    # A single pixel-sized chart checks coordinate convention, interpolation,
    # and coverage without relying on any vehicle or baked image.
    uv=np.asarray(((0,0),(4/RES,0),(0,4/RES)))
    y,x,w,inside=raster(uv)
    require(len(x)>0 and np.allclose(w.sum(axis=1),1) and np.all(w>=0),"raster control")
    require(np.allclose(w@uv,np.stack(((x+.5)/RES,(y+.5)/RES),axis=1)),"pixel-center reconstruction")
    image=np.zeros((RES,RES,4),np.float32)
    image[0,0]=(.25,.5,.75,1)
    data,ok=sample(image,np.asarray(((.5/RES,.5/RES),(10.5/RES,10.5/RES))))
    require(ok.tolist()==[True,False] and np.allclose(data[0],(.25,.5,.75,1)),"source sampling validity control")
    # Sharp corner outside a flat patch: the normal ray cannot hit but
    # closest-surface projection has a unique, oriented solution.
    ps=[Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0),(1,1,0))]
    n=Vector((0,0,1))
    h={"positions":ps,"normals":[n.copy() for _ in ps],"faces":[(0,1,2),(1,3,2)]}
    tree=BVHTree.FromPolygons(ps,h["faces"],all_triangles=True,epsilon=0)
    patches=planar_patches(h)
    require(patches==[0,0],"coplanar shared-edge patch control")
    p=Vector((1.01,.5,.001))
    require(tree.ray_cast(p,-n,.1)[0] is None,"sharp-edge no-ray control")
    hit=oriented_recovery(tree,p,n,n,h,1.,patches)
    require(hit["status"]=="CANDIDATE" and hit["candidate"]["distance_fraction"]<.02,
            "oriented closest edge recovery control")
    require(oriented_recovery(tree,p,-n,-n,h,1.,patches)["status"]=="NO_CANDIDATE",
            "opposite orientation rejection control")
    require(oriented_recovery(tree,Vector((1.2,.5,0)),n,n,h,1.,patches)["status"]=="NO_CANDIDATE",
            "distance rejection control")
    require(oriented_recovery(tree,p,n,n,h,1.,patches,set())["status"]=="NO_CANDIDATE",
            "semantic domain exclusion control")
    # Two disconnected parallel faces at equal distance are not one surface.
    ps=[Vector((x,y,z)) for z in (-.002,.002) for x,y in ((0,0),(1,0),(0,1))]
    h={"positions":ps,"normals":[n.copy() for _ in ps],"faces":[(0,1,2),(3,4,5)]}
    tree=BVHTree.FromPolygons(ps,h["faces"],all_triangles=True,epsilon=0)
    patches=planar_patches(h)
    require(patches==[0,1] and oriented_recovery(tree,Vector((.2,.2,0)),n,n,h,1.,patches)["status"]=="AMBIGUOUS",
            "disconnected parallel surface ambiguity control")
    # Coplanar support identifies the original face, not nearby bevel or
    # another parallel sheet. The point is beyond the shortened face edge.
    ps=[Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0),(0,0,-.001),(1,0,-.001),(0,1,-.001))]
    h={"positions":ps,"normals":[n.copy() for _ in ps],"faces":[(0,1,2),(3,4,5)]}
    tree=BVHTree.FromPolygons(ps,h["faces"],all_triangles=True,epsilon=0)
    patches=planar_patches(h);p=Vector((.51,.51,0))
    proof=support_plane_recovery(tree,p,n,n,h,1.,patches)
    require(proof["status"]=="CANDIDATE" and proof["candidate"]["face"]==0 and proof["support_patches"]==1,
            "exact support-plane control")
    require(support_plane_recovery(tree,p,n,n,h,1.,patches,{1})["status"]=="NO_CANDIDATE",
            "parallel displaced face rejection")
    require(support_plane_recovery(tree,p,-n,-n,h,1.,patches)["status"]=="NO_CANDIDATE",
            "support-plane reverse orientation rejection")
    require(support_plane_recovery(tree,Vector((.8,.8,0)),n,n,h,1.,patches)["status"]=="NO_CANDIDATE",
            "support-plane distance rejection")
    print("APEX_CROSS_LOD_TEXEL_CONTROLS PASS",flush=True)

def main():
    controls()
    src,dst,maps,ao,out=map(Path,sys.argv[sys.argv.index("--")+1:]);out.mkdir()
    a,b=load_uv(src),load_uv(dst);keys=pair(a,b);hashes=[digest(src),digest(dst)]
    owner=np.zeros((RES,RES),bool);interior=owner.copy()
    uv_map=np.full((RES,RES,2),np.nan,np.float32);parts=[]
    for k in keys:
        others=lambda asset:[(j[1],v) for j,v in asset["parts"].items() if j[0]==k[0] and j!=k]
        parts.append(project_part(k,a["parts"][k],b["parts"][k],others(a),others(b),owner,uv_map,interior))
    valid=np.isfinite(uv_map).all(axis=2)
    require(not np.any(valid & ~owner),"projection outside target")
    y,x=np.nonzero(valid);channels={}
    input_maps={c:ao if c=="ao" else maps/(c+".png") for c in CHANNELS}
    input_hashes={k:digest(v) for k,v in input_maps.items()}
    for c,path in input_maps.items():
        image=read_map(path,c=="albedo")
        data,ok=sample(image,uv_map[y,x])
        result=np.zeros((RES,RES,4),np.float32);result[y,x]=data
        channels[c]=save_map(out,c,result)|{"unresolved_source_samples":int((~ok).sum()),
            "missing_interior_samples":int((~ok & interior[y,x]).sum())}
    missing=int((interior & ~valid).sum())
    unresolved=int((owner & ~valid).sum())
    require(sum(p["counts"].get("texels",0) for p in parts)==int(owner.sum()),"component raster accounting")
    require(sum(p["counts"].get("NO_CANDIDATE",0)+p["counts"].get("AMBIGUOUS",0) for p in parts)==unresolved,
            "component unresolved accounting")
    # Coverage is now required on every owned pixel, not only interior pixels.
    # Padding is a later stage; it must not hide failed geometric correspondence.
    coverage=np.zeros((RES,RES,4),np.float32)
    coverage[:,:,0]=owner & ~valid
    coverage[:,:,1]=valid
    coverage[:,:,2]=interior & ~valid
    coverage[:,:,3]=owner
    coverage_receipt=save_map(out,"projection-coverage",coverage)
    result={"status":"PASS" if unresolved==0 and missing==0 and all(v["unresolved_source_samples"]==0 for v in channels.values()) else "FAIL",
        "coverage_diagnostic":coverage_receipt,"coverage_policy":"all owned pixel centers",
        "source_target_hashes":hashes,"input_maps":input_hashes,"resolution":RES,"texels":int(owner.sum()),
        "interior_texels":int(interior.sum()),"mapped_texels":int(valid.sum()),"unresolved_texels":int((owner & ~valid).sum()),
        "unresolved_interior":missing,"components":parts,"channels":channels,
        "normal_transfer":"NOT_RUN","padding":"NOT_RUN","scope":"LOD0 scalar/color/occlusion per-pixel experimental transfer"}
    require(hashes==[digest(src),digest(dst)] and input_hashes=={k:digest(v) for k,v in input_maps.items()},"cross-LOD input mutation")
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_CROSS_LOD_TEXELS "+json.dumps(result,sort_keys=True,allow_nan=False),flush=True)

if __name__=="__main__":main()
