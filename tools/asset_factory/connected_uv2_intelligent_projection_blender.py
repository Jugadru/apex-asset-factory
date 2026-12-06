"""Diagnose original ray misses; independently compare bounded alternatives."""
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import load,pair
from asset_factory.connected_uv2_projection_preflight_blender import audit,WEIGHTS
from asset_factory.connected_uv2_projection_policy import (RANGES,CONE_DEGREES,MIN_AUTHORED_DOT,
    barycentric,unit,dot,select,classify)
from asset_factory.legacy_authored_chain import require
from asset_factory.build import digest

METHODS=("face","cone15","cone30","cone45","nearest")
def blend(values,face,weights):
    return sum((values[i]*w for i,w in zip(face,weights)),Vector((0,0,0)))

def candidate(hit,high,normal,diagonal,direction):
    if hit[0] is None:return None
    point,geometric,face_id,distance=hit
    face=high["faces"][face_id]
    weights=barycentric(tuple(point),*(tuple(high["positions"][i]) for i in face))
    source_normal=unit(tuple(blend(high["normals"],face,weights)))
    return {"face":face_id,"barycentric":weights,"point_fraction":tuple(float(x)/diagonal for x in point),
            "distance_fraction":float(distance)/diagonal,"source_normal":source_normal,
            "authored_dot":max(-1.,min(1.,dot(tuple(normal),source_normal))),
            "geometric_dot":max(-1.,min(1.,float(normal.dot(geometric.normalized())))),
            "direction":direction}

def ray_candidates(tree,p,n,high,normal,diagonal,label):
    return [c for sign in (1,-1) if (c:=candidate(tree.ray_cast(p,n*sign,diagonal*RANGES[-1]),high,
               normal,diagonal,label+":"+str(sign))) is not None]

def alternative(tree,p,n,face_n,high,diagonal,nearest):
    result={"face":ray_candidates(tree,p,face_n,high,n,diagonal,"face")}
    axis=min((Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))),key=lambda a:abs(a.dot(n)))
    t=n.cross(axis).normalized()
    b=n.cross(t).normalized()
    for degree in CONE_DEGREES:
        theta=math.radians(degree)
        label="cone"+str(degree)
        hits=[]
        for k in range(8):
            phi=k*math.pi/4
            direction=(n*math.cos(theta)+(t*math.cos(phi)+b*math.sin(phi))*math.sin(theta)).normalized()
            hits.extend(ray_candidates(tree,p,direction,high,n,diagonal,label+":"+str(k)))
        result[label]=hits
    c=candidate(nearest,high,n,diagonal,"nearest")
    result["nearest"]=[c] if c is not None else []
    return result


# P0-02 experiments only. Original method and promotion gates remain unchanged.
RIMS={"Rim_L_F","Rim_L_R","Rim_R_F","Rim_R_R"}
HOLDOUT=((.5,.3,.2),(.2,.5,.3),(.3,.2,.5))

def cluster(values,eps):
    groups=[]
    for v in sorted(values):
        if not groups or v-groups[-1][0]>eps:groups.append([v])
        else:groups[-1].append(v)
    return tuple(sum(g)/len(g) for g in groups)

def ring_frame(part,diagonal):
    # Verified by wheel_detail.verify_wheel_details: GLB local axle is Y.
    ps=part["positions"];eps=diagonal*1e-6
    rs=cluster([math.hypot(p[0],p[2]) for p in ps],eps)
    ys=cluster([float(p[1]) for p in ps],eps)
    require(len(rs)==len(ys)==2 and rs[0]>eps and rs[1]-rs[0]>eps
            and ys[1]-ys[0]>eps and abs(ys[0]+ys[1])<=eps,"unsupported rim profile")
    polygons=[sorted(set((float(p[0]),float(p[2])) for p in ps
                         if abs(math.hypot(p[0],p[2])-r)<=eps),
                     key=lambda p:math.atan2(p[1],p[0])) for r in rs]
    require(all(len(poly)>=3 for poly in polygons),"invalid rim polygon")
    bands={};face_bands=[]
    for fi,face in enumerate(part["faces"]):
        points=[ps[i] for i in face]
        labels=[label for label,ok in (
            ("cap_low",all(abs(p[1]-ys[0])<=eps for p in points)),
            ("cap_high",all(abs(p[1]-ys[1])<=eps for p in points)),
            ("inner",all(abs(math.hypot(p[0],p[2])-rs[0])<=eps for p in points)),
            ("outer",all(abs(math.hypot(p[0],p[2])-rs[1])<=eps for p in points))) if ok]
        require(len(labels)==1,"rim triangle crosses profile band")
        band=labels[0];face_bands.append(band);bands.setdefault(band,[]).append(fi)
    require(set(bands)=={"cap_low","cap_high","inner","outer"},"incomplete rim bands")
    trees={b:(ids,BVHTree.FromPolygons(ps,[part["faces"][i] for i in ids],
                                      all_triangles=True,epsilon=0.0)) for b,ids in bands.items()}
    return {"ys":ys,"polygons":polygons,"face_bands":face_bands,"trees":trees,"eps":eps}

def cross2(a,b):return a[0]*b[1]-a[1]*b[0]

def chord_radius(polygon,d,eps):
    hits=[]
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        e=(b[0]-a[0],b[1]-a[1]);den=cross2(d,e)
        if abs(den)<=eps:continue
        t=cross2(a,e)/den;s=cross2(a,d)/den
        if t>0 and -1e-6<=s<=1+1e-6:hits.append(t)
    require(bool(hits) and max(hits)-min(hits)<=eps*4,"nonunique radial intersection")
    return min(hits)

def fraction(value,lo,hi,eps):
    require(hi-lo>eps,"collapsed profile")
    if value<lo-eps or value>hi+eps:return None
    return min(1.,max(0.,(value-lo)/(hi-lo))) # endpoint roundoff only

def radial(p,n,fi,source,target,high,diagonal):
    r=math.hypot(p[0],p[2])
    if r<=source["eps"]:return [],[],{"status":"ZERO_RADIUS"}
    d=(float(p[0])/r,float(p[2])/r);axis=Vector((d[0],0,d[1]))
    band=target["face_bands"][fi];ids,tree=source["trees"][band]
    rays=[]
    for sign in (1,-1):
        hit=tree.ray_cast(p,axis*sign,diagonal*RANGES[-1])
        if hit[0] is not None:
            rays.append(candidate((hit[0],hit[1],ids[hit[2]],hit[3]),high,n,diagonal,
                                  "radial_ray:"+str(sign))|{"profile_band":band})
    tr=[chord_radius(poly,d,target["eps"]) for poly in target["polygons"]]
    sr=[chord_radius(poly,d,source["eps"]) for poly in source["polygons"]]
    axial=fraction(float(p[1]),*target["ys"],target["eps"])
    rho=fraction(r,*tr,target["eps"])
    if axial is None or rho is None:return rays,[],{"status":"OUTSIDE_TARGET_PROFILE","band":band}
    qr=sr[0]+rho*(sr[1]-sr[0]);qy=source["ys"][0]+axial*(source["ys"][1]-source["ys"][0])
    if band=="inner":qr=sr[0]
    if band=="outer":qr=sr[1]
    if band=="cap_low":qy=source["ys"][0]
    if band=="cap_high":qy=source["ys"][1]
    q=Vector((qr*d[0],qy,qr*d[1]))
    # Nearest only verifies constructed q on the exact band; never substitutes nearest to p.
    hit=tree.find_nearest(q)
    if hit[0] is None or hit[3]>source["eps"]:
        return rays,[],{"status":"PROFILE_ORACLE_REJECTED","band":band}
    c=candidate((hit[0],hit[1],ids[hit[2]],(hit[0]-p).length),high,n,diagonal,"radial_profile")
    return rays,[c|{"profile_band":band,"oracle_error_fraction":float(hit[3])/diagonal,
                    "radial_fraction":rho,"axial_fraction":axial}],{"status":"CONSTRUCTED","band":band}

def open_edges(part):
    # Exact position weld: UV/normal duplicates are not material seams.
    edges={}
    for fi,face in enumerate(part["faces"]):
        for i,j in zip(face,face[1:]+face[:1]):
            a,b=tuple(part["positions"][i]),tuple(part["positions"][j])
            if a!=b:edges.setdefault(tuple(sorted((a,b))),[]).append(fi)
    return {k:v[0] for k,v in edges.items() if len(v)==1}

def shared_edges(part,others):
    own=open_edges(part)
    return {m:[(edge,own[edge]) for edge in sorted(own.keys() & open_edges(other).keys())]
            for m,other in sorted(others,key=lambda x:x[0])}

def segment_point(p,edge):
    a,b=map(Vector,edge);v=b-a
    return a+max(0.,min(1.,float((p-a).dot(v)/v.length_squared)))*v

def boundary(tree,p,n,high,diagonal,source_edges,target_edges):
    edge_hits=[];rays=[];target_dist={}
    for m,edges in target_edges.items():
        if edges:target_dist[m]=min((p-segment_point(p,e)).length for e,_ in edges)/diagonal
    for m,edges in source_edges.items():
        td=target_dist.get(m)
        if td is None or td>RANGES[-1]:continue
        for edge,fi in edges:
            q=segment_point(p,edge);dist=(q-p).length
            if dist>diagonal*RANGES[-1]:continue
            a,b,c=(high["positions"][i] for i in high["faces"][fi])
            gn=(b-a).cross(c-a).normalized()
            info={"neighbor_material":m,"target_boundary_fraction":td,"source_boundary_edge":edge}
            edge_hits.append(candidate((q,gn,fi,dist),high,n,diagonal,"boundary_edge")|info)
            if dist<=diagonal*1e-6:continue
            hit=tree.ray_cast(p,(q-p).normalized(),diagonal*RANGES[-1])
            # Never query a different material for selectable hits.
            if hit[0] is not None and hit[2]==fi and (hit[0]-q).length<=diagonal*1e-6:
                rays.append(candidate(hit,high,n,diagonal,"boundary_ray")|info)
    return rays,edge_hits,{"status":"SHARED_EDGE" if target_dist else "NO_SHARED_TARGET_EDGE",
        "source_edges":{m:len(e) for m,e in source_edges.items()},
        "target_edges":{m:len(e) for m,e in target_edges.items()},"target_boundary_fraction":target_dist}

def special_select(hits,limit):
    return select([c for c in hits if c.get("target_boundary_fraction",0.)<=limit],limit)

def special_measure(context,p,n,fi,tree,high,diagonal):
    if context is None:return None
    if context["kind"]=="rim":
        a,b,details=radial(p,n,fi,context["source"],context["target"],high,diagonal)
        methods={"radial_ray":a,"radial_profile":b}
    else:
        a,b,details=boundary(tree,p,n,high,diagonal,context["source"],context["target"])
        methods={"boundary_ray":a,"boundary_edge":b}
    return {"details":details,"methods":{name:{str(limit):special_select(hits,limit)
                for limit in RANGES} for name,hits in methods.items()}}

def special_summary(records):
    result={}
    for name in ("radial_ray","radial_profile","boundary_ray","boundary_edge"):
        eligible=[r for r in records if name in r["methods"]]
        if not eligible:continue
        result[name]={}
        for limit in RANGES:
            outcomes=[r["methods"][name][str(limit)] for r in eligible]
            result[name][str(limit)]={status:sum(o["status"]==status for o in outcomes)
                                      for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")}
            result[name][str(limit)]["candidate_geometric_opposite"]=sum(
                o["status"]=="CANDIDATE" and o["candidate"]["geometric_dot"]<0 for o in outcomes)
    return result

def special_controls():
    eps=1e-7
    require(abs(chord_radius([(1.,0.),(0.,1.),(-1.,0.),(0.,-1.)],
                             (math.sqrt(.5),math.sqrt(.5)),eps)-math.sqrt(.5))<eps,"radial chord oracle")
    require(fraction(2.,1.,3.,eps)==.5 and fraction(.5,1.,3.,eps) is None,"no extrapolation")
    def ring(k):
        ps=[Vector((r*math.cos(2*math.pi*i/k),y,r*math.sin(2*math.pi*i/k)))
            for r,y in ((1.,-.5),(2.,-.5),(2.,.5),(1.,.5)) for i in range(k)]
        fs=[]
        for j in range(4):
            for i in range(k):
                a=j*k+i;b=j*k+(i+1)%k;c=((j+1)%4)*k+(i+1)%k;d=((j+1)%4)*k+i
                fs.extend(((a,b,c),(a,c,d)))
        return {"positions":ps,"normals":[Vector((0,-1,0)) for _ in ps],"faces":fs}
    high,low=ring(8),ring(4)
    _,hits,_=radial(Vector((.75,-.5,.75)),Vector((0,-1,0)),0,
                    ring_frame(high,6.),ring_frame(low,6.),high,6.)
    require(len(hits)==1 and abs(hits[0]["radial_fraction"]-.5)<1e-6
            and (Vector(hits[0]["point_fraction"])*6-Vector((1.5/math.sqrt(2),-.5,1.5/math.sqrt(2)))).length<1e-5,
            "constructed radial profile oracle")
    a={"positions":[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],"faces":[(0,1,2)]}
    b={"positions":[(1.,0.,0.),(0.,0.,0.),(0.,-1.,0.)],"faces":[(0,1,2)]}
    c={"positions":[(0.,0.,1.),(1.,0.,1.),(0.,-1.,1.)],"faces":[(0,1,2)]}
    shared=shared_edges(a,[("paint",b),("unrelated",c)])
    require(len(shared["paint"])==1 and not shared["unrelated"],"material seam isolation")
    h={**a,"positions":list(map(Vector,a["positions"])),"normals":[Vector((0,0,1))]*3}
    tree=BVHTree.FromPolygons(h["positions"],h["faces"],all_triangles=True)
    _,hits,_=boundary(tree,Vector((.25,-.01,0)),Vector((0,0,1)),h,1.,shared,shared)
    require(len(hits)==1 and hits[0]["neighbor_material"]=="paint"
            and special_select(hits,.02)["status"]=="CANDIDATE"
            and special_select(hits,.005)["status"]=="NO_CANDIDATE","boundary range and isolation")
    print("APEX_SPECIALIZED_PROJECTION_CONTROLS PASS",flush=True)


# P0-02 follow-up: preserve a signed interior offset instead of collapsing onto a seam.
# Existing boundary methods remain byte-for-byte unchanged; new methods are comparators.
SEAM_ALIGNMENT=math.cos(math.radians(15))
SEAM_TIE=.001

def edge_frame(edge,fi,part):
    a,b=map(Vector,edge);t=(b-a).normalized()
    pts=[Vector(part["positions"][i]) for i in part["faces"][fi]]
    # Compare in the same mathutils precision domain, including synthetic double inputs.
    endpoints=(tuple(a),tuple(b))
    third=[v for v in pts if tuple(v) not in endpoints]
    require(len(third)==1,"seam edge not incident to triangle")
    inward=third[0]-a
    inward=(inward-t*inward.dot(t)).normalized()
    require(inward.length>0,"degenerate seam frame")
    return t,inward

def seam_transport(p,n,high,low,tree,diagonal,source_edges,target_edges):
    out=[];attempts=0;eps=diagonal*1e-6
    for material,tes in target_edges.items():
        ses=source_edges.get(material,[])
        if not tes or not ses:continue
        target_rows=sorted(((float((p-segment_point(p,e)).length),e,fi) for e,fi in tes),
                           key=lambda x:(x[0],x[1],x[2]))
        nearest=target_rows[0][0]
        if nearest>diagonal*RANGES[-1]:continue
        for td,te,tf in target_rows:
            if td-nearest>SEAM_TIE*diagonal:break
            tq=segment_point(p,te);tt,ti=edge_frame(te,tf,low)
            # Signed target-side offset, retaining tangential/normal residual in receipt.
            offset=p-tq
            depth=float(offset.dot(ti))
            if depth<=eps:continue
            source_rows=[]
            for se,sf in ses:
                st,si=edge_frame(se,sf,high)
                if abs(st.dot(tt))<SEAM_ALIGNMENT or si.dot(ti)<=0:continue
                sq=segment_point(tq,se);sd=float((sq-tq).length)
                if sd<=diagonal*RANGES[-1]:
                    source_rows.append((sd,se,sf,sq,si))
            source_rows.sort(key=lambda r:(r[0],r[1],r[2]))
            if not source_rows:continue
            for sd,se,sf,sq,si in source_rows:
                if sd-source_rows[0][0]>SEAM_TIE*diagonal:break
                attempts+=1
                q=sq+depth*si
                # Verify constructed interior point using only the current material.
                hit=tree.find_nearest(q)
                if hit[0] is None or hit[3]>eps:continue
                # Reject collapse back to any material boundary.
                if min((hit[0]-segment_point(hit[0],edge)).length for edge,_ in ses)<=eps:continue
                c=candidate((hit[0],hit[1],hit[2],(hit[0]-p).length),high,n,diagonal,"boundary_transport")
                if c["geometric_dot"]<0:continue
                out.append(c|{"neighbor_material":material,"target_boundary_fraction":td/diagonal,
                    "seam_displacement_fraction":sd/diagonal,"interior_depth_fraction":depth/diagonal,
                    "oracle_error_fraction":float(hit[3])/diagonal,"source_boundary_edge":se,
                    "target_boundary_edge":te})
    return out,attempts

def transport_select(hits,limit):
    return special_select([c for c in hits if c["seam_displacement_fraction"]<=limit],limit)

def orientation_probe(tree,p,n,face_n,high,diagonal,chosen):
    # Enumerate nearby primitive candidates, not just the single nearest hit.
    # Never flip normals or alter vertices/indices. A candidate must agree with
    # BOTH target geometric and authored normals, and source winding.
    base=candidate(chosen,high,n,diagonal,"original") if chosen is not None else None
    raw=tree.find_nearest_range(p,diagonal*RANGES[-1])
    hits=[]
    for hit in raw:
        c=candidate(hit,high,n,diagonal,"oriented_surface")
        if c is None:continue
        geom=hit[1].normalized()
        if c["geometric_dot"]<0 or geom.dot(face_n)<0 or geom.dot(Vector(c["source_normal"]))<0:continue
        hits.append(c|{"source_geometry_vs_authored":float(geom.dot(Vector(c["source_normal"]))),
                       "source_geometry_vs_target_geometry":float(geom.dot(face_n))})
    diagnostics={"target_geometry_vs_authored":float(face_n.dot(n)),
                 "original":base,"nearby_primitives":len(raw),"orientation_filtered":len(hits)}
    if base is not None:
        geom=chosen[1].normalized()
        diagnostics.update(source_geometry_vs_authored=float(geom.dot(Vector(base["source_normal"]))),
                           source_geometry_vs_target_geometry=float(geom.dot(face_n)))
    return {"diagnostics":diagnostics,"methods":{"oriented_surface":{str(limit):select(hits,limit)
                                                        for limit in RANGES}}}

def followup_controls():
    # Translated material seam: map a strictly interior point, not the edge.
    def tri(y,sign):
        return {"positions":[(0.,y,0.),(1.,y,0.),(0.,y+sign,0.)],
                "normals":[(0.,0.,1.)]*3,"faces":[(0,1,2) if sign>0 else (1,0,2)]}
    h=tri(.02,1);l=tri(0.,1)
    se=shared_edges(h,[("paint",tri(.02,-1))]);te=shared_edges(l,[("paint",tri(0.,-1))])
    hv={**h,"positions":list(map(Vector,h["positions"])),"normals":list(map(Vector,h["normals"]))}
    tree=BVHTree.FromPolygons(hv["positions"],hv["faces"],all_triangles=True,epsilon=0.0)
    hits,_=seam_transport(Vector((.25,.01,0)),Vector((0,0,1)),hv,l,tree,1.,se,te)
    require(len(hits)==1 and transport_select(hits,.05)["status"]=="CANDIDATE"
            and transport_select(hits,.005)["status"]=="NO_CANDIDATE"
            and (Vector(hits[0]["point_fraction"])-Vector((.25,.03,0))).length<1e-6,
            "interior seam transport oracle")
    require(not seam_transport(Vector((.25,-.01,0)),Vector((0,0,1)),hv,l,tree,1.,se,te)[0],
            "seam transport rejects outside target side")
    require(not seam_transport(Vector((.25,.01,0)),Vector((0,0,1)),hv,l,tree,1.,{},te)[0],
            "seam transport rejects unmatched material")
    # Nearer reversed winding vs farther positively oriented sheet.
    ps=[Vector(x) for x in ((0,0,0),(0,1,0),(1,0,0),(0,0,.02),(1,0,.02),(0,1,.02))]
    mesh={"positions":ps,"normals":[Vector((0,0,1))]*6,"faces":[(0,1,2),(3,4,5)]}
    tree=BVHTree.FromPolygons(ps,mesh["faces"],all_triangles=True,epsilon=0.0)
    p=Vector((.2,.2,.001));n=Vector((0,0,1))
    result=orientation_probe(tree,p,n,n,mesh,1.,tree.find_nearest(p))
    o=result["methods"]["oriented_surface"]["0.05"]
    require(result["diagnostics"]["original"]["geometric_dot"]<0 and o["status"]=="CANDIDATE"
            and o["candidate"]["face"]==1 and o["candidate"]["geometric_dot"]>0,
            "orientation winding oracle")
    print("APEX_FOLLOWUP_PROJECTION_CONTROLS PASS",flush=True)

def followup_summary(rows):
    return {name:{str(limit):{status:sum(r["methods"][name][str(limit)]["status"]==status
            for r in rows if name in r["methods"]) for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")}
            for limit in RANGES} for name in ("boundary_transport","oriented_surface")
            if any(name in r["methods"] for r in rows)}


# P0-02 revision: exact immutable triangle identity and longitudinal cabin charts.
# New comparators do not change any previous method, threshold or promotion gate.
def corner_key(part,i):
    return tuple(part["positions"][i]),tuple(part["normals"][i])

def oriented_key(part,face):
    corners=tuple(corner_key(part,i) for i in face)
    return min(corners[i:]+corners[:i] for i in range(3))

def identity_index(part):
    index={}
    for fi,face in enumerate(part["faces"]):
        index.setdefault(oriented_key(part,face),[]).append(fi)
    return index

def identity_probe(p,n,fi,high,low,index,diagonal):
    tf=low["faces"][fi];matches=index.get(oriented_key(low,tf),[])
    info={"matches":matches,"status":"NO_EXACT_FACE"}
    hits=[]
    if len(matches)!=1:
        info["status"]="AMBIGUOUS_IDENTITY" if matches else "NO_EXACT_FACE"
        return hits,info
    sf=matches[0];face=high["faces"][sf]
    a,b,c=(high["positions"][i] for i in face)
    gn=(b-a).cross(c-a).normalized()
    # Evaluate the exact face even if overlapping faces tie in the spatial BVH.
    ws=barycentric(tuple(p),tuple(a),tuple(b),tuple(c))
    q=blend(high["positions"],face,ws)
    hit=candidate((q,gn,sf,(q-p).length),high,n,diagonal,"exact_triangle")
    info.update(status="EXACT_IDENTITY",face=sf,authored_dot=hit["authored_dot"],
                geometric_dot=hit["geometric_dot"],distance_fraction=hit["distance_fraction"],
                source_geometry_vs_authored=float(gn.dot(Vector(hit["source_normal"]))))
    if hit["distance_fraction"]>1e-6 or hit["authored_dot"]<1-1e-6:
        info["status"]="IDENTITY_NUMERIC_DRIFT"
    elif hit["geometric_dot"]<0 or info["source_geometry_vs_authored"]<0:
        # Do not count genuinely inverted authored-vs-geometric normals as recovered.
        info["status"]="AUTHORED_GEOMETRY_CONFLICT"
    else:hits.append(hit)
    return hits,info

def cabin_chart(part,others):
    # advanced_body_layout.curved_cabin: 16-point cross sections at longitudinal
    # stations. GLB (x,height,-longitudinal). The cap is intentionally unsupported.
    rings={}
    for mesh in [part]+[p for _,p in others]:
        for x,y,z in mesh["positions"]:
            rings.setdefault(float(z),set()).add((float(x),float(y)))
    if not rings or any(len(r)!=16 for r in rings.values()):
        return None
    labels={}
    for z,ring in rings.items():
        cy=(min(y for x,y in ring)+max(y for x,y in ring))/2
        ordered=sorted(ring,key=lambda v:math.atan2(v[1]-cy,v[0]))
        for j,(x,y) in enumerate(ordered):labels[(x,y,z)]=j
    charts={};strips={}
    for fi,face in enumerate(part["faces"]):
        pts=[tuple(float(v) for v in part["positions"][i]) for i in face]
        js={labels[p] for p in pts};zs={p[2] for p in pts}
        if len(zs)==1:continue
        if len(js)!=2 or len(zs)!=2:return None
        strip=next((j for j in sorted(js) if (j+1)%16 in js),None)
        if strip is None:return None
        uv=tuple((float(labels[p]!=strip),p[2]) for p in pts)
        charts[fi]=(strip,uv);strips.setdefault(strip,[]).append((fi,uv))
    return {"charts":charts,"strips":strips}

def line_segments(chart,strip,u):
    # A triangle on the strip has two distinct transverse labels, 0 and 1.
    rows=[]
    for fi,uv in chart["strips"].get(strip,[]):
        zs=[]
        for a,b in zip(uv,uv[1:]+uv[:1]):
            if a[0]!=b[0]:
                t=(u-a[0])/(b[0]-a[0])
                if 0<=t<=1:zs.append(a[1]+t*(b[1]-a[1]))
        if len(zs)==2 and max(zs)>min(zs):rows.append((min(zs),max(zs),fi,uv))
    return sorted(rows,key=lambda r:(r[0],r[1],r[2]))

def intervals(rows,eps):
    result=[]
    for lo,hi,fi,uv in rows:
        if not result or lo>result[-1][1]+eps:result.append([lo,hi])
        else:result[-1][1]=max(result[-1][1],hi)
    return result

def cabin_probe(p,n,fi,weights,face_n,high,source_chart,target_chart,diagonal):
    info={"status":"UNSUPPORTED_CHART"}
    if source_chart is None or target_chart is None or fi not in target_chart["charts"]:
        return [],info
    strip,uv=target_chart["charts"][fi]
    u,z=(sum(w*v[k] for w,v in zip(weights,uv)) for k in (0,1))
    eps=diagonal*1e-6
    if not 0<u<1:return [],{"status":"STRIP_EDGE"}
    src=line_segments(source_chart,strip,u);dst=line_segments(target_chart,strip,u)
    si,ti=intervals(src,eps),intervals(dst,eps)
    info={"status":"DOMAIN_MISMATCH","strip":strip,"transverse":u,
          "source_intervals":si,"target_intervals":ti}
    # Preserve material interval order; never map to a different connected interval
    # merely because it is closer. The material-specific chart excludes other material.
    if len(si)!=len(ti) or not si:return [],info
    ids=[i for i,(lo,hi) in enumerate(ti) if lo+eps<z<hi-eps]
    if len(ids)!=1:return [],info|{"status":"TARGET_NOT_INTERIOR"}
    i=ids[0];lo,hi=ti[i];a,b=si[i]
    if b-a<=2*eps:return [],info|{"status":"COLLAPSED_SOURCE_INTERVAL"}
    rho=(z-lo)/(hi-lo);qz=a+rho*(b-a)
    if not a+eps<qz<b-eps:return [],info|{"status":"SOURCE_NOT_INTERIOR"}
    hits=[]
    for slo,shi,sf,suv in src:
        if not slo-eps<=qz<=shi+eps:continue
        # Independent 2D barycentric reconstruction in strip coordinates.
        try:ws=barycentric((u,qz,0.),*((v[0],v[1],0.) for v in suv))
        except ValueError:continue
        if min(ws)<-1e-6:continue
        face=high["faces"][sf]
        q=blend(high["positions"],face,ws)
        a3,b3,c3=(high["positions"][j] for j in face)
        gn=(b3-a3).cross(c3-a3).normalized()
        hit=candidate((q,gn,sf,(q-p).length),high,n,diagonal,"cabin_interval")
        if hit["geometric_dot"]<0 or gn.dot(face_n)<0:continue
        if hit["distance_fraction"]>RANGES[-1]:continue
        hits.append(hit|{"strip":strip,"transverse":u,"interval":i,
                         "relative_depth":rho,"source_longitudinal":qz,"target_longitudinal":z,
                         "source_interval":si[i],"target_interval":ti[i]})
    return hits,info|{"status":"CONSTRUCTED" if hits else "NO_INTERIOR_ORIENTED_HIT",
                     "relative_depth":rho,"source_longitudinal":qz,"target_longitudinal":z}

def revision_controls():
    # Exact directed triangle identity rejects reverse winding and keeps distinct faces.
    h={"positions":[Vector(v) for v in ((0,0,0),(1,0,0),(0,1,0))],
       "normals":[Vector((0,0,1))]*3,"faces":[(0,2,1),(0,1,2)]}
    l={**h,"faces":[(0,1,2)]}
    p=Vector((.2,.3,0));n=Vector((0,0,1))
    hits,info=identity_probe(p,n,0,h,l,identity_index(h),1.)
    require(len(hits)==1 and hits[0]["face"]==1 and info["status"]=="EXACT_IDENTITY",
            "exact identity rejects reverse winding")
    l={**h,"faces":[(0,2,1)]}
    hits,info=identity_probe(p,n,0,h,l,identity_index(h),1.)
    require(not hits and info["status"]=="AUTHORED_GEOMETRY_CONFLICT","identity does not hide normal conflict")
    # Parametric patch with source longitudinal material interval shifted +.02.
    src={"charts":{0:(0,((0.,.02),(1.,.02),(0.,1.02))),1:(0,((1.,.02),(1.,1.02),(0.,1.02)))},
         "strips":{0:[(0,((0.,.02),(1.,.02),(0.,1.02))),(1,((1.,.02),(1.,1.02),(0.,1.02)))]}}
    dst={"charts":{0:(0,((0.,0.),(1.,0.),(0.,1.)))},
         "strips":{0:[(0,((0.,0.),(1.,0.),(0.,1.))),(1,((1.,0.),(1.,1.),(0.,1.)))]}}
    h={"positions":[Vector(v) for v in ((0,.02,0),(1,.02,0),(0,1.02,0),(1,1.02,0))],
       "normals":[Vector((0,0,1))]*4,"faces":[(0,1,2),(1,3,2)]}
    hits,info=cabin_probe(Vector((.2,.3,0)),n,0,(.5,.2,.3),n,h,src,dst,1.)
    require(len(hits)==1 and abs(hits[0]["relative_depth"]-.3)<1e-6
            and (Vector(hits[0]["point_fraction"])-Vector((.2,.32,0))).length<1e-6,
            "cabin interval independent interior oracle")
    require(select(hits,.005)["status"]=="NO_CANDIDATE" and select(hits,.05)["status"]=="CANDIDATE",
            "cabin interval range")
    require(not cabin_probe(Vector((.2,.3,0)),n,0,(.5,.2,.3),n,h,
                            {"charts":{},"strips":{}},dst,1.)[0],"cabin interval rejects unmatched material domain")
    print("APEX_REVISION_PROJECTION_CONTROLS PASS",flush=True)


# P0-02 copy-only experiments. Preserve original geometry, thresholds and receipts.
def triangle_geometry(part,face):
    a,b,c=(Vector(part["positions"][i]) for i in face)
    cross=(b-a).cross(c-a)
    require(cross.length>0,"degenerate experimental triangle")
    return cross.normalized(),float(cross.length)/2

def triangle_min_dot(part,face):
    gn,_=triangle_geometry(part,face)
    return min(float(gn.dot(Vector(part["normals"][i]).normalized())) for i in face)

def quad_trial(part,fi):
    # Only a shared oppositely directed edge and identical flat authored normals
    # may identify a potential original quad. Do not flip individual windings.
    face=part["faces"][fi]
    normals={tuple(part["normals"][i]) for i in face}
    if len(normals)!=1:return []
    # GLB splits corners; use exact position+normal keys, not raw vertex IDs.
    keys=[corner_key(part,i) for i in face]
    trials=[]
    for fj,other in enumerate(part["faces"]):
        if fj==fi or {tuple(part["normals"][i]) for i in other}!=normals:continue
        oks=[corner_key(part,i) for i in other]
        if len(set(keys)&set(oks))!=2:continue
        for k in range(3):
            a,b,c=face[k],face[(k+1)%3],face[(k+2)%3]
            for j in range(3):
                if (oks[j],oks[(j+1)%3])!=(keys[(k+1)%3],keys[k]):continue
                d=other[(j+2)%3]
                if corner_key(part,c)==corner_key(part,d):continue
                # Outer cycle a,d,b,c; retain all directed outer edges.
                new=((a,d,c),(d,b,c))
                try:
                    metrics=[triangle_geometry(part,t) for t in new]
                except ValueError:continue
                old=[triangle_geometry(part,t) for t in (face,other)]
                old_area=sum(x[1] for x in old);new_area=sum(x[1] for x in metrics)
                # Explicitly measure changed surface area; never call a nonplanar
                # diagonal swap identical geometry.
                trials.append({"faces":[fi,fj],"old_min_dot":min(triangle_min_dot(part,t) for t in (face,other)),
                    "new_min_dot":min(triangle_min_dot(part,t) for t in new),
                    "old_area":old_area,"new_area":new_area,"area_change_fraction":abs(new_area-old_area)/old_area,
                    "old_triangles":[face,other],"new_triangles":new,
                    "old_triangle_normal_dot":float(old[0][0].dot(old[1][0])),
                    "new_triangle_normal_dot":float(metrics[0][0].dot(metrics[1][0]))})
    return trials

def steering_copy_trial(part):
    # Whole-part per-corner orientation audit, not just known failing samples.
    original=[triangle_min_dot(part,f) for f in part["faces"]]
    bad=[i for i,d in enumerate(original) if d<0]
    trials=[t for i in bad for t in quad_trial(part,i)]
    selected=[];used=set()
    for t in sorted(trials,key=lambda t:(-t["new_min_dot"],t["area_change_fraction"],t["faces"])):
        if t["new_min_dot"]<=0 or used.intersection(t["faces"]):continue
        selected.append(t);used.update(t["faces"])
    copy={**part,"faces":list(part["faces"])}
    for t in selected:
        for i,f in zip(t["faces"],t["new_triangles"]):copy["faces"][i]=f
    result=[triangle_min_dot(copy,f) for f in copy["faces"]]
    require(len(copy["faces"])==len(part["faces"]) and copy["positions"]==part["positions"]
            and copy["normals"]==part["normals"],"copy trial mutated attributes")
    require(all(b>=0 or a<0 for a,b in zip(original,result)),"copy trial introduced negative face")
    # Compare all historical and holdout interpolated normals on candidate copy.
    def scan(mesh,weights):
        dots=[]
        for f in mesh["faces"]:
            gn,_=triangle_geometry(mesh,f)
            ns=[Vector(v) for v in mesh["normals"]]
            for w in weights:dots.append(float(gn.dot(blend(ns,f,w).normalized())))
        return {"samples":len(dots),"opposite":sum(v<0 for v in dots),"minimum_dot":min(dots)}
    return {"original_negative_faces":bad,"copy_negative_faces":[i for i,d in enumerate(result) if d<0],
            "trials":trials,"selected":selected,"original_historical":scan(part,WEIGHTS),
            "copy_historical":scan(copy,WEIGHTS),"original_holdout":scan(part,HOLDOUT),
            "copy_holdout":scan(copy,HOLDOUT),"vertices_unchanged":True,
            "normals_unchanged":True,"triangle_count_unchanged":True,
            "scope":"in-memory experimental topology; no export, no UV/tangent qualification"}

def cabin_adaptive(p,n,fi,weights,face_n,high,source_chart,target_chart,diagonal):
    # Independent comparator: retain material interval ordinal and longitudinal
    # relative depth. Sample bounded transverse offsets; no cross-strip change.
    if source_chart is None or target_chart is None or fi not in target_chart["charts"]:
        return [],{"status":"UNSUPPORTED_CHART"}
    strip,uv=target_chart["charts"][fi]
    u,z=(sum(w*v[k] for w,v in zip(weights,uv)) for k in (0,1))
    eps=diagonal*1e-6
    ti=intervals(line_segments(target_chart,strip,u),eps)
    ids=[i for i,(lo,hi) in enumerate(ti) if lo+eps<z<hi-eps]
    if len(ids)!=1:return [],{"status":"TARGET_NOT_INTERIOR"}
    i=ids[0];lo,hi=ti[i];rho=(z-lo)/(hi-lo)
    hits=[];rejected={"domain":0,"barycentric":0,"orientation":0,"distance":0,"authored":0}
    for delta in (0.,-.025,.025,-.05,.05,-.1,.1):
        su=u+delta
        if not 0<su<1:continue
        src=line_segments(source_chart,strip,su);si=intervals(src,eps)
        if len(si)!=len(ti) or si[i][1]-si[i][0]<=2*eps:
            rejected["domain"]+=1;continue
        a,b=si[i];qz=a+rho*(b-a)
        if not a+eps<qz<b-eps:continue
        for slo,shi,sf,suv in src:
            if not slo-eps<=qz<=shi+eps:continue
            try:ws=barycentric((su,qz,0.),*((v[0],v[1],0.) for v in suv))
            except ValueError:
                rejected["barycentric"]+=1;continue
            if min(ws)<-1e-6:continue
            face=high["faces"][sf];q=blend(high["positions"],face,ws)
            gn,_=triangle_geometry(high,face)
            hit=candidate((q,gn,sf,(q-p).length),high,n,diagonal,"cabin_adaptive")
            if hit["geometric_dot"]<0 or gn.dot(face_n)<0:
                rejected["orientation"]+=1;continue
            if hit["distance_fraction"]>RANGES[-1]:
                rejected["distance"]+=1;continue
            if hit["authored_dot"]<MIN_AUTHORED_DOT:
                rejected["authored"]+=1;continue
            hits.append(hit|{"strip":strip,"transverse":su,"target_transverse":u,
                       "transverse_shift":delta,"interval":i,"relative_depth":rho,
                       "source_interval":si[i],"target_interval":ti[i]})
    return hits,{"status":"CONSTRUCTED" if hits else "NO_INTERIOR_ORIENTED_HIT","rejected":rejected}

def adaptive_select(hits,limit):
    # Smallest chart shift first; keep ambiguity screening within that shift.
    eligible=[c for c in hits if c["distance_fraction"]<=limit]
    if not eligible:return select([],limit)
    shift=min(abs(c["transverse_shift"]) for c in eligible)
    return select([c for c in eligible if abs(c["transverse_shift"])==shift],limit)

def copy_controls():
    # Convex planar quad: alternative diagonal keeps area and oriented boundary.
    p={"positions":[(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)],
       "normals":[(0.,0.,1.)]*4,"faces":[(0,1,2),(0,2,3)]}
    trial=quad_trial(p,0)
    require(len(trial)==1 and trial[0]["new_min_dot"]>0.999 and trial[0]["area_change_fraction"]<1e-6,
            "copy diagonal independent planar oracle")
    bad={**p,"faces":[(0,1,2),(0,3,2)]}
    require(not quad_trial(bad,0),"copy rejects same-directed shared edge")
    # Interior chart transport, no relaxed distance or material domain.
    src={"charts":{0:(0,((0.,.02),(1.,.02),(0.,1.02)))},
         "strips":{0:[(0,((0.,.02),(1.,.02),(0.,1.02))),(1,((1.,.02),(1.,1.02),(0.,1.02)))]}}
    dst={"charts":{0:(0,((0.,0.),(1.,0.),(0.,1.)))},
         "strips":{0:[(0,((0.,0.),(1.,0.),(0.,1.))),(1,((1.,0.),(1.,1.),(0.,1.)))]}}
    h={"positions":[Vector(v) for v in ((0,.02,0),(1,.02,0),(0,1.02,0),(1,1.02,0))],
       "normals":[Vector((0,0,1))]*4,"faces":[(0,1,2),(1,3,2)]}
    n=Vector((0,0,1))
    hits,_=cabin_adaptive(Vector((.2,.3,0)),n,0,(.5,.2,.3),n,h,src,dst,1.)
    outcome=adaptive_select(hits,.05)
    require(outcome["status"]=="CANDIDATE" and outcome["candidate"]["transverse_shift"]==0
            and adaptive_select(hits,.005)["status"]=="NO_CANDIDATE","adaptive chart zero shift priority")
    require(not cabin_adaptive(Vector((.2,.3,0)),n,0,(.5,.2,.3),n,h,
                            {"charts":{},"strips":{}},dst,1.)[0],"adaptive chart material isolation")
    print("APEX_COPY_PROJECTION_CONTROLS PASS",flush=True)


# Copy-only root-cause experiments. No original asset or generator is rewritten.
def continuous_tube(path,radius,sides=10):
    from asset_factory.detail_layout import tube_mesh,sub,unit,cross
    vertices,faces=tube_mesh(path,radius,sides)
    require(sides%2==0,"half-turn requires an even ring")
    offsets=[];frames=[]
    for i,p in enumerate(path):
        tangent=unit(sub(path[min(i+1,len(path)-1)],path[max(i-1,0)]))
        reference=(0,0,1) if abs(tangent[2])<.92 else (1,0,0)
        u=unit(cross(tangent,reference))
        require(abs(abs(u[1])-1)<1e-10,"unsupported nonplanar tube frame")
        offsets.append(0 if u[1]>0 else sides//2)
        frames.append({"ring":i,"reference":reference,"u":u,"offset":offsets[-1]})
    # Reindex the exact existing vertices, rather than synthesizing a new rim.
    remap=[i*sides+(j+offsets[i])%sides for i in range(len(path)) for j in range(sides)]
    repaired=[tuple(remap[j] for j in face) for face in faces]
    return vertices,faces,repaired,frames

def native_tube_metrics(vertices,faces):
    import bpy,bmesh
    mesh=bpy.data.meshes.new("APEX_copy_only_tube")
    try:
        mesh.from_pydata(vertices,[],faces);mesh.update()
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:bm.free()
        mesh.update();mesh.calc_loop_triangles()
        ps=[v.co.copy() for v in mesh.vertices]
        triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
        dots=[];negative=[];area=0.
        for i,t in enumerate(mesh.loop_triangles):
            a,b,c=(ps[j] for j in t.vertices)
            cross=(b-a).cross(c-a)
            require(cross.length>0,"degenerate tube triangle")
            d=float(cross.normalized().dot(mesh.polygons[t.polygon_index].normal))
            dots.append(d);area+=float(cross.length)/2
            if d<0:negative.append(i)
        edges={}
        for f in triangles:
            for a,b in zip(f,f[1:]+f[:1]):
                edges.setdefault(tuple(sorted((a,b))),[]).append((a,b))
        manifold=all(len(v)==2 and v[0]==v[1][::-1] for v in edges.values())
        volume=sum(float(ps[a].dot(ps[b].cross(ps[c])))/6 for a,b,c in triangles)
        tree=BVHTree.FromPolygons(ps,triangles,all_triangles=True,epsilon=0.0)
        intersections=sorted((a,b) for a,b in tree.overlap(tree) if a<b and not set(triangles[a])&set(triangles[b]))
        return {"vertices":len(ps),"triangles":len(triangles),"negative_triangles":negative,
                "minimum_dot":min(dots),"area_m2":area,"signed_volume_m3":volume,
                "closed_oriented_manifold":manifold,"nonadjacent_bvh_overlaps":intersections}
    finally:bpy.data.meshes.remove(mesh)

def steering_frame_trial(part):
    from asset_factory.detail_layout import design
    request=json.loads((Path(__file__).resolve().parent/"demo_wheel_2012.json").read_text())
    rim=next(p for p in design(request) if p["name"]=="Steering_Rim")
    vertices,original,repaired,frames=continuous_tube(rim["path"],rim["radius"])
    # Match original native GLB vertex positions in both directions; GLB Y-up.
    expected=[Vector((x,z,-y)) for x,y,z in vertices]
    actual=[Vector(v) for v in sorted(set(tuple(v) for v in part["positions"]))]
    error=max(max(min((p-q).length for q in actual) for p in expected),
              max(min((p-q).length for q in expected) for p in actual))
    require(error<=1e-6 and len(expected)==len(actual),"steering procedural provenance mismatch")
    before=native_tube_metrics(vertices,original);after=native_tube_metrics(vertices,repaired)
    require(before["triangles"]==after["triangles"]==len(part["faces"])
            and before["vertices"]==after["vertices"]==len(actual),"frame copy topology count drift")
    return {"frames":frames,"half_turn_transitions":sum(a["offset"]!=b["offset"] for a,b in zip(frames,frames[1:])),
            "original_vertex_set_error_m":error,"original":before,"copy":after,
            "area_change_fraction":abs(after["area_m2"]-before["area_m2"])/before["area_m2"],
            "scope":"native Blender mesh copy only; UV, tangents, exported GLB, Godot and render not qualified"}

def anchored_longitudinal(z,lo,hi,a,b,eps):
    # A single monotone mapping for the whole material interval. Keep two common
    # interior physical anchors where possible, not a sample-dependent clamp.
    left=max(lo,a);right=min(hi,b)
    pairs=[(lo,a)]
    if right-left>8*eps:
        pairs.extend((x,x) for x in (left+.25*(right-left),left+.75*(right-left))
                     if lo+eps<x<hi-eps and a+eps<x<b-eps)
    pairs.append((hi,b))
    require(all(x1>x0 and y1>y0 for (x0,y0),(x1,y1) in zip(pairs,pairs[1:])),"nonmonotone anchored chart")
    for (x0,y0),(x1,y1) in zip(pairs,pairs[1:]):
        if x0<=z<=x1:return y0+(z-x0)/(x1-x0)*(y1-y0),pairs
    raise ValueError("anchored chart extrapolation")

def cabin_anchored(p,n,fi,weights,face_n,high,source_chart,target_chart,diagonal,tree,mapper=anchored_longitudinal):
    nearest=tree.find_nearest(p)
    info={"status":"UNSUPPORTED_CHART","same_material_nearest_fraction":float(nearest[3])/diagonal if nearest[0] is not None else None}
    if source_chart is None or target_chart is None or fi not in target_chart["charts"]:return [],info
    strip,uv=target_chart["charts"][fi]
    u,z=(sum(w*v[k] for w,v in zip(weights,uv)) for k in (0,1))
    eps=diagonal*1e-6
    src=line_segments(source_chart,strip,u);dst=line_segments(target_chart,strip,u)
    si,ti=intervals(src,eps),intervals(dst,eps)
    ids=[i for i,(lo,hi) in enumerate(ti) if lo+eps<z<hi-eps]
    info.update(strip=strip,transverse=u,target_longitudinal=z,source_intervals=si,target_intervals=ti,status="DOMAIN_MISMATCH")
    if len(si)!=len(ti) or len(ids)!=1 or not 0<u<1:return [],info
    i=ids[0];lo,hi=ti[i];a,b=si[i]
    if b-a<=2*eps:return [],info
    qz,anchors=mapper(z,lo,hi,a,b,eps)
    linear=a+(z-lo)/(hi-lo)*(b-a)
    info.update(anchors=anchors,source_longitudinal=qz,linear_longitudinal=linear,
                longitudinal_lower_bound_fraction=max(a-z,z-b,0.)/diagonal,
                status="NO_INTERIOR_ORIENTED_HIT")
    if not a+eps<qz<b-eps:return [],info
    hits=[];distances=[]
    for slo,shi,sf,suv in src:
        if not slo-eps<=qz<=shi+eps:continue
        try:ws=barycentric((u,qz,0.),*((v[0],v[1],0.) for v in suv))
        except ValueError:continue
        if min(ws)<-1e-6:continue
        face=high["faces"][sf];q=blend(high["positions"],face,ws)
        gn,_=triangle_geometry(high,face)
        c=candidate((q,gn,sf,(q-p).length),high,n,diagonal,"cabin_anchored")
        distances.append(c["distance_fraction"])
        if c["geometric_dot"]<0 or gn.dot(face_n)<0 or c["authored_dot"]<MIN_AUTHORED_DOT:continue
        if c["distance_fraction"]>RANGES[-1]:continue
        hits.append(c|{"strip":strip,"transverse":u,"interval":i,"source_longitudinal":qz,
                       "target_longitudinal":z,"source_interval":si[i],"target_interval":ti[i],
                       "anchors":anchors})
    info.update(status="CONSTRUCTED" if hits else "NO_INTERIOR_ORIENTED_HIT",
                minimum_constructed_distance_fraction=min(distances) if distances else None)
    return hits,info


def curved_longitudinal(z,lo,hi,a,b,eps):
    # Fixed monotone endpoint compression, no per-sample fitting or distance
    # relaxation. Interior shared anchors and endpoints remain invariant.
    _,pairs=anchored_longitudinal(z,lo,hi,a,b,eps)
    for j,((x0,y0),(x1,y1)) in enumerate(zip(pairs,pairs[1:])):
        if x0<=z<=x1:
            t=(z-x0)/(x1-x0)
            if len(pairs)>2 and j==0 and y0>x0:t=t*t
            elif len(pairs)>2 and j==len(pairs)-2 and y1<x1:t=1-(1-t)**2
            return y0+t*(y1-y0),pairs
    raise ValueError("curved chart extrapolation")

def export_steering_copy(path):
    # Standalone component experiment, not a production atlas or vehicle.
    import bpy,bmesh
    from asset_factory.detail_layout import design
    request=json.loads((Path(__file__).resolve().parent/"demo_wheel_2012.json").read_text())
    rim=next(p for p in design(request) if p["name"]=="Steering_Rim")
    vs,_,fs,_=continuous_tube(rim["path"],rim["radius"])
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
    mesh=bpy.data.meshes.new("Steering_Rim")
    mesh.from_pydata(vs,[],fs);mesh.update()
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh)
    finally:bm.free()
    mesh.update();mesh.calc_loop_triangles()
    # Triangulate explicitly so the independent test chart corresponds exactly
    # to the serialized triangles. UV0 mirrors the original planar convention.
    points=[tuple(v.co) for v in mesh.vertices]
    tris=[tuple(t.vertices) for t in mesh.loop_triangles]
    authored=[tuple(mesh.polygons[t.polygon_index].normal) for t in mesh.loop_triangles]
    bpy.data.meshes.remove(mesh)
    mesh=bpy.data.meshes.new("Steering_Rim")
    mesh.from_pydata(points,[],tris);mesh.update()
    ob=bpy.data.objects.new("Steering_Rim",mesh);bpy.context.collection.objects.link(ob)
    mat=bpy.data.materials.new("carbon");mat.use_nodes=True
    bs=mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(.025,.027,.03,1)
    bs.inputs["Metallic"].default_value=.15;bs.inputs["Roughness"].default_value=.4
    mesh.materials.append(mat)
    uv=mesh.uv_layers.new(name="UVMap")
    uv2=mesh.uv_layers.new(name="UV2")
    side=16
    require(len(tris)<=side*side,"test atlas capacity")
    for i,poly in enumerate(mesh.polygons):
        for j,idx in enumerate(poly.loop_indices):
            x,y,z=mesh.vertices[mesh.loops[idx].vertex_index].co
            uv.data[idx].uv=((x+2)/4,(y+4)/8) if abs(authored[i][2])>.5 else ((y+4)/8,z/2)
            a,b=((.125,.125),(.875,.125),(.125,.875))[j]
            uv2.data[idx].uv=((i%side+a)/side,(i//side+b)/side)
    mesh.uv_layers.active_index=0;uv.active_render=True
    # UV0 planar projection can be degenerate on the original tube. Do not
    # silently claim tangent qualification: measure both channels separately.
    def uv_area(layer,poly):
        a,b,c=(layer.data[i].uv for i in poly.loop_indices)
        return abs((b-a).cross(c-a))/2
    deg0=sum(uv_area(uv,p)<=1e-12 for p in mesh.polygons)
    deg2=sum(uv_area(uv2,p)<=1e-12 for p in mesh.polygons)
    # Use the existing aspect-preserving UV0 repair on collapsed faces only.
    from asset_factory.uv_repair import projected
    for poly in mesh.polygons:
        if uv_area(uv,poly)<=1e-12:
            coords=projected([tuple(mesh.vertices[i].co) for i in poly.vertices])
            for idx,coord in zip(poly.loop_indices,coords):uv.data[idx].uv=coord
    require(not any(uv_area(uv,p)<=1e-12 for p in mesh.polygons),"corrected fixture UV0 repair")
    mesh.calc_tangents(uvmap="UV2")
    invalid=sum(not all(math.isfinite(x) for x in l.tangent) or l.tangent.length<.99 or
                abs(l.tangent.dot(mesh.corner_normals[l.index].vector))>1e-5 for l in mesh.loops)
    require(deg2==0 and invalid==0,"experimental UV2 tangent failure")
    # Separate raw component for insertion into copies of the full original
    # vehicle. Export the test fixture and raw source independently.
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",export_yup=True,
                             export_normals=True,export_texcoords=True,export_tangents=True)
    # This fixture is intentionally untextured; keep the strict PBR reader intact.
    from asset_factory.validate_glb import read_document
    from asset_factory.connected_uv2_projection_parts import inventory
    doc,buf,_,_=read_document(path)
    part=inventory(doc,buf)["parts"][("Steering_Rim","carbon")]
    check=audit(part,part)
    expected={tuple(Vector((x,z,-y))) for x,y,z in vs}
    actual=set(tuple(p) for p in part["positions"])
    require(expected==actual and len(part["faces"])==236 and check["misses"]==0
            and check["opposite_normal_hits"]==0,"corrected exported component identity/projection")
    # Repeat the same export with only UV0 for the existing strict raw vehicle pipeline.
    mesh.uv_layers.remove(uv2)
    mesh.uv_layers.active_index=0
    raw_path=path.with_name(path.stem+"-raw.glb")
    bpy.ops.export_scene.gltf(filepath=str(raw_path),export_format="GLB",export_yup=True,
                             export_normals=True,export_texcoords=True,export_tangents=False)
    rd,rb,_,_=read_document(raw_path)
    raw=inventory(rd,rb)["parts"][("Steering_Rim","carbon")]
    require(set(tuple(p) for p in raw["positions"])==expected and len(raw["faces"])==236,
            "raw corrected component provenance")
    return {"triangles":236,"unique_positions":len(actual),"historical_samples":check["samples"],
            "historical_misses":check["misses"],"historical_opposite":check["opposite_normal_hits"],
            "uv0_degenerate_triangles":deg0,"test_uv2_degenerate_triangles":deg2,
            "test_uv2_invalid_loop_tangents":invalid,
            "scope":"standalone corrected component with synthetic test UV2; production UV/tangent atlas not qualified"}

def root_controls():
    path=[(math.cos(i*math.pi/6),0.,math.sin(i*math.pi/6)) for i in range(12)]
    vs,old,new,frames=continuous_tube(path,.13)
    require(any(f["offset"] for f in frames) and any(not f["offset"] for f in frames),"tube frame control lacks transitions")
    a=native_tube_metrics(vs,old);b=native_tube_metrics(vs,new)
    require(a["vertices"]==b["vertices"] and a["triangles"]==b["triangles"] and
            b["closed_oriented_manifold"] and not b["negative_triangles"] and b["signed_volume_m3"]>0,
            "continuous frame synthetic native oracle")
    q,pairs=anchored_longitudinal(.5,0.,1.,.2,1.2,1e-6)
    require(abs(q-.5)<1e-10 and len(pairs)==4 and
            anchored_longitudinal(0.,0.,1.,.2,1.2,1e-6)[0]==.2 and
            anchored_longitudinal(1.,0.,1.,.2,1.2,1e-6)[0]==1.2,
            "anchored monotone interval oracle")
    print("APEX_ROOT_PROJECTION_CONTROLS PASS",flush=True)
    q,pairs=curved_longitudinal(.1,0.,1.,.2,1.2,1e-6)
    linear,_=anchored_longitudinal(.1,0.,1.,.2,1.2,1e-6)
    require(.2<q<linear and curved_longitudinal(0.,0.,1.,.2,1.2,1e-6)[0]==.2 and curved_longitudinal(1.,0.,1.,.2,1.2,1e-6)[0]==1.2,"curved mapping control")

def inspect_part(key,source,target,other_parts,target_other_parts):
    reference=audit(source,target)
    high={**source,"positions":[Vector(p) for p in source["positions"]],
          "normals":[Vector(n) for n in source["normals"]]}
    lp=[Vector(p) for p in target["positions"]];ln=[Vector(n) for n in target["normals"]]
    tree=BVHTree.FromPolygons(high["positions"],high["faces"],all_triangles=True,epsilon=0.0)
    diagonal=reference["source_local_diagonal"];eps=diagonal*1e-6
    other_trees=[(material,BVHTree.FromPolygons([Vector(p) for p in part["positions"]],part["faces"],
                    all_triangles=True,epsilon=0.0)) for material,part in other_parts]
    context=None
    if key[0] in RIMS and key[1]=="alloy":
        context={"kind":"rim","source":ring_frame(high,diagonal),"target":ring_frame(target,diagonal)}
    elif key[0]=="Canopy" and key[1] in ("glass","paint"):
        context={"kind":"boundary","source":shared_edges(source,other_parts),
                 "target":shared_edges(target,target_other_parts)}
    followup=[];followup_holdout=[];steering_holdout_samples=0
    steering=key==("Steering_Rim","carbon")
    identity=identity_index(high) if steering else None
    cabin_source=cabin_chart(source,other_parts) if context and context["kind"]=="boundary" and other_parts else None
    cabin_target=cabin_chart(target,target_other_parts) if context and context["kind"]=="boundary" and target_other_parts else None
    def follow(p,n,fi,face_n,chosen,wi,weights):
        if steering:
            row=orientation_probe(tree,p,n,face_n,high,diagonal,chosen)
        elif context and context["kind"]=="boundary":
            hits,attempts=seam_transport(p,n,high,target,tree,diagonal,context["source"],context["target"])
            row={"diagnostics":{"attempts":attempts},"methods":{"boundary_transport":{
                    str(limit):transport_select(hits,limit) for limit in RANGES}}}
        else:return None
        if steering:
            hits,diagnostics=identity_probe(p,n,fi,high,target,identity,diagonal)
            method="exact_triangle"
        else:
            hits,diagnostics=cabin_probe(p,n,fi,weights,face_n,high,cabin_source,cabin_target,diagonal)
            method="cabin_interval"
        revision={"diagnostics":diagnostics,"methods":{method:{str(limit):select(hits,limit) for limit in RANGES}}}
        if not steering:
            hits,detail=cabin_adaptive(p,n,fi,weights,face_n,high,cabin_source,cabin_target,diagonal)
            revision["adaptive"]={"diagnostics":detail,"outcomes":{str(limit):adaptive_select(hits,limit) for limit in RANGES}}
            hits,detail=cabin_anchored(p,n,fi,weights,face_n,high,cabin_source,cabin_target,diagonal,tree)
            revision["anchored"]={"diagnostics":detail,"outcomes":{str(limit):select(hits,limit) for limit in RANGES}}
            hits,detail=cabin_anchored(p,n,fi,weights,face_n,high,cabin_source,cabin_target,diagonal,tree,curved_longitudinal)
            revision["curved"]={"diagnostics":detail,"outcomes":{str(limit):select(hits,limit) for limit in RANGES}}
        return {"component":key[0],"material":key[1],"target_face":fi,"sample":wi,**row,"revision":revision}
    records=[];misses=opposites=0
    for fi,face in enumerate(target["faces"]):
        face_n=(lp[face[1]]-lp[face[0]]).cross(lp[face[2]]-lp[face[0]])
        require(face_n.length>0,"degenerate target triangle")
        face_n.normalize()
        for wi,weights in enumerate(WEIGHTS):
            p=blend(lp,face,weights)
            n=blend(ln,face,weights).normalized()
            nearest=tree.find_nearest(p)
            if nearest[0] is not None and nearest[3]<=eps:
                chosen=nearest
            else:
                hits=[tree.ray_cast(p,d,diagonal*RANGES[-1]) for d in (n,-n)]
                valid=[h for h in hits if h[0] is not None]
                chosen=min(valid,key=lambda h:h[3]) if valid else None
            miss=chosen is None
            opposite=not miss and math.degrees(math.acos(max(-1.,min(1.,n.dot(chosen[1].normalized())))))>90
            misses+=miss;opposites+=opposite
            if not (miss or opposite):continue
            new=follow(p,n,fi,face_n,chosen,wi,weights)
            if new is not None:followup.append(new)
            nearest_fraction=float(nearest[3])/diagonal if nearest[0] is not None else None
            base=candidate(chosen,high,n,diagonal,"original") if chosen is not None else None
            methods=alternative(tree,p,n,face_n,high,diagonal,nearest)
            alternatives={name:{str(limit):select(hits,limit) for limit in RANGES} for name,hits in methods.items()}
            # Cross-material proximity is evidence only; never a selectable candidate.
            other=[]
            for material,other_tree in other_trees:
                hit=other_tree.find_nearest(p)
                if hit[0] is not None:other.append({"material":material,"distance_fraction":float(hit[3])/diagonal})
            other.sort(key=lambda x:(x["distance_fraction"],x["material"]))
            records.append({"component":key[0],"material":key[1],"target_face":fi,"sample":wi,
                "target_barycentric":weights,"classification":classify(miss,nearest_fraction),
                "target_position":tuple(p),"target_normal":tuple(n),"baseline":base,
                "nearest_fraction":nearest_fraction,"other_material_nearest":other[:1],
                "alternatives":alternatives,
                "specialized":special_measure(context,p,n,fi,tree,high,diagonal)})
    require(misses==reference["misses"] and opposites==reference["opposite_normal_hits"],"original preflight reproduction mismatch")
    holdout=[];holdout_samples=0;holdout_misses=0;holdout_opposite=0
    if context is not None:
        for fi,face in enumerate(target["faces"]):
            for wi,weights in enumerate(HOLDOUT):
                p=blend(lp,face,weights);n=blend(ln,face,weights).normalized()
                nearest=tree.find_nearest(p)
                if nearest[0] is not None and nearest[3]<=eps:chosen=nearest
                else:
                    hits=[tree.ray_cast(p,d,diagonal*RANGES[-1]) for d in (n,-n)]
                    valid=[h for h in hits if h[0] is not None]
                    chosen=min(valid,key=lambda h:h[3]) if valid else None
                miss=chosen is None
                opposite=not miss and n.dot(chosen[1].normalized())<0
                holdout_samples+=1;holdout_misses+=miss;holdout_opposite+=opposite
                if miss or opposite:
                    holdout.append({"target_face":fi,"sample":wi,"target_barycentric":weights,
                                    "miss":miss,"opposite":opposite,
                                    **special_measure(context,p,n,fi,tree,high,diagonal)})
        require(len(holdout)==holdout_misses+holdout_opposite,"holdout accounting")
    if steering or (context and context["kind"]=="boundary"):
        for fi,face in enumerate(target["faces"]):
            face_n=(lp[face[1]]-lp[face[0]]).cross(lp[face[2]]-lp[face[0]]).normalized()
            for wi,weights in enumerate(HOLDOUT):
                p=blend(lp,face,weights);n=blend(ln,face,weights).normalized()
                nearest=tree.find_nearest(p)
                if nearest[0] is not None and nearest[3]<=eps:chosen=nearest
                else:
                    hits=[tree.ray_cast(p,d,diagonal*RANGES[-1]) for d in (n,-n)]
                    valid=[h for h in hits if h[0] is not None]
                    chosen=min(valid,key=lambda h:h[3]) if valid else None
                if steering:steering_holdout_samples+=1
                if chosen is None or n.dot(chosen[1].normalized())<0:
                    followup_holdout.append(follow(p,n,fi,face_n,chosen,wi,weights))
    selected=[r["specialized"] for r in records if r["specialized"] is not None]
    info={"component":key[0],"material":key[1],"kind":context["kind"],
          "historical_problem_count":len(selected),"methods":special_summary(selected),
          "holdout_samples":holdout_samples,"holdout_misses":holdout_misses,
          "holdout_opposite":holdout_opposite,"holdout_methods":special_summary(holdout)} if context else None
    if info is not None:
        info["holdout_records"]=holdout
    followup_info=None
    if steering or (context and context["kind"]=="boundary"):
        require(len(followup)==misses+opposites,"followup historical coverage")
        if not steering:require(len(followup_holdout)==len(holdout),"boundary holdout drift")
        followup_info={"component":key[0],"material":key[1],"historical_count":len(followup),
                       "holdout_count":len(followup_holdout),"holdout_samples":steering_holdout_samples if steering else holdout_samples,
                       "methods":followup_summary(followup),"holdout_methods":followup_summary(followup_holdout),
                       "records":followup,"holdout_records":followup_holdout}
    if followup_info is not None:
        method="exact_triangle" if steering else "cabin_interval"
        def rev_summary(rows):
            return {str(limit):{status:sum(r["revision"]["methods"][method][str(limit)]["status"]==status
                        for r in rows) for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")}
                    for limit in RANGES}
        followup_info["revision"]={"method":method,"historical":rev_summary(followup),
            "holdout":rev_summary(followup_holdout),
            "historical_reasons":{status:sum(r["revision"]["diagnostics"]["status"]==status for r in followup)
                  for status in sorted({r["revision"]["diagnostics"]["status"] for r in followup})},
            "holdout_reasons":{status:sum(r["revision"]["diagnostics"]["status"]==status for r in followup_holdout)
                  for status in sorted({r["revision"]["diagnostics"]["status"] for r in followup_holdout})}}
        if steering:
            followup_info["revision"]["identity_cases"]=[{"target_face":r["target_face"],"sample":r["sample"],
                **r["revision"]["diagnostics"]} for r in followup]
    if followup_info is not None:
        if steering:
            followup_info["copy_trial"]={"source":steering_copy_trial(source),"target":steering_copy_trial(target)}
            followup_info["frame_trial"]={"source":steering_frame_trial(source),"target":steering_frame_trial(target)}
        else:
            def adaptive_summary(rows):
                return {str(limit):{status:sum(r["revision"]["adaptive"]["outcomes"][str(limit)]["status"]==status
                            for r in rows) for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")} for limit in RANGES}
            followup_info["adaptive"]={"historical":adaptive_summary(followup),"holdout":adaptive_summary(followup_holdout),
                "historical_cases":[{"face":r["target_face"],"sample":r["sample"],
                    "previous":r["revision"]["methods"]["cabin_interval"]["0.1"]["status"],
                    **r["revision"]["adaptive"]} for r in followup if r["revision"]["methods"]["cabin_interval"]["0.1"]["status"]!="CANDIDATE"],
                "holdout_cases":[{"face":r["target_face"],"sample":r["sample"],
                    "previous":r["revision"]["methods"]["cabin_interval"]["0.1"]["status"],
                    **r["revision"]["adaptive"]} for r in followup_holdout if r["revision"]["methods"]["cabin_interval"]["0.1"]["status"]!="CANDIDATE"]}
            def anchored_summary(rows):
                return {str(limit):{status:sum(r["revision"]["anchored"]["outcomes"][str(limit)]["status"]==status
                            for r in rows) for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")} for limit in RANGES}
            followup_info["anchored"]={"historical":anchored_summary(followup),"holdout":anchored_summary(followup_holdout),
                "historical_cases":[{"face":r["target_face"],"sample":r["sample"],**r["revision"]["anchored"]}
                    for r in followup if r["revision"]["adaptive"]["outcomes"]["0.1"]["status"]!="CANDIDATE"],
                "holdout_cases":[{"face":r["target_face"],"sample":r["sample"],**r["revision"]["anchored"]}
                    for r in followup_holdout if r["revision"]["adaptive"]["outcomes"]["0.1"]["status"]!="CANDIDATE"]}
            def curved_summary(rows):
                return {str(limit):{status:sum(r["revision"]["curved"]["outcomes"][str(limit)]["status"]==status
                            for r in rows) for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")} for limit in RANGES}
            followup_info["curved"]={"historical":curved_summary(followup),"holdout":curved_summary(followup_holdout),
                "historical_cases":[{"face":r["target_face"],"sample":r["sample"],**r["revision"]["curved"]}
                    for r in followup if r["revision"]["anchored"]["outcomes"]["0.1"]["status"]!="CANDIDATE"],
                "holdout_cases":[{"face":r["target_face"],"sample":r["sample"],**r["revision"]["curved"]}
                    for r in followup_holdout if r["revision"]["anchored"]["outcomes"]["0.1"]["status"]!="CANDIDATE"]}
    return reference,records,info,followup_info

def summary(records):
    groups={}
    for name in METHODS:
        groups[name]={str(limit):{status:sum(r["alternatives"][name][str(limit)]["status"]==status for r in records)
            for status in ("CANDIDATE","AMBIGUOUS","NO_CANDIDATE")} for limit in RANGES}
    return groups

def main():
    special_controls()
    followup_controls()
    revision_controls()
    copy_controls()
    root_controls()
    source,target,out=map(Path,sys.argv[sys.argv.index("--")+1:])
    hashes={"source":digest(source),"target":digest(target)}
    high=load(source);low=load(target)
    keys=pair(high,low);records=[];parts=[];special_parts=[];holdout_records=[];followup_parts=[];followup_records=[]
    for key in keys:
        others=[(k[1],v) for k,v in high["parts"].items() if k[0]==key[0] and k!=key]
        target_others=[(k[1],v) for k,v in low["parts"].items() if k[0]==key[0] and k!=key]
        ref,rows,info,new=inspect_part(key,high["parts"][key],low["parts"][key],others,target_others)
        if new is not None:
            followup_records.append(new)
            followup_parts.append({k:v for k,v in new.items() if k not in ("records","holdout_records")}|
                ({"orientation_diagnostics":[{"target_face":r["target_face"],"sample":r["sample"],
                    **r["diagnostics"],"outcome":r["methods"]["oriented_surface"]["0.1"]}
                    for r in new["records"]]} if key==("Steering_Rim","carbon") else {}))
        if info is not None:
            holdout_records.extend({"component":key[0],"material":key[1],**r} for r in info.pop("holdout_records"))
            special_parts.append(info)
        records.extend(rows)
        parts.append({"component":key[0],"material":key[1],"samples":ref["samples"],
                      "misses":ref["misses"],"opposite":ref["opposite_normal_hits"]})
    for part in parts:
        part["followup_records"]=[r for r in followup_records if
                (r["component"],r["material"])==(part["component"],part["material"])]
        part["specialized_holdout_records"]=[r for r in holdout_records if
                (r["component"],r["material"])==(part["component"],part["material"])]
    misses=sum(r["misses"] for r in parts);opposite=sum(r["opposite"] for r in parts)
    require(len(records)==misses+opposite,"incomplete problem record coverage")
    require(hashes=={"source":digest(source),"target":digest(target)},"original asset mutation")
    result={"status":"MEASURED","source_sha256":hashes["source"],"target_sha256":hashes["target"],
            "samples":sum(r["samples"] for r in parts),"misses":misses,"opposite":opposite,
            "source_triangles":sum(len(v["faces"]) for v in high["parts"].values()),
            "target_triangles":sum(len(v["faces"]) for v in low["parts"].values()),
            "methods":summary(records),"components":parts,
            "specialized_components":special_parts,"followup_components":followup_parts,"followup_controls":"PASS","revision_controls":"PASS","copy_controls":"PASS","root_controls":"PASS",
            "specialized_controls":"PASS","specialized_scope":"diagnostic only; no automatic replacement",
            "records":records,
            "screening":{"ranges":RANGES,"min_authored_dot":MIN_AUTHORED_DOT,"cone_degrees":CONE_DEGREES},
            "nearest_only_diagnostic":True,"geometry":"UNCHANGED","vehicle_bake":"NOT_RUN","promotion":"BLOCKED"}
    if ("Steering_Rim","carbon") in high["parts"]:
        result["steering_export"]=export_steering_copy(out.with_suffix(".glb"))
    out.write_text(json.dumps(result,sort_keys=True,allow_nan=False))
    print("APEX_INTELLIGENT_PROJECTION "+json.dumps({k:v for k,v in result.items() if k not in ("components","records")},sort_keys=True),flush=True)
if __name__=="__main__":main()
