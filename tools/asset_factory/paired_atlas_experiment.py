"""Experimental pair-chart atlas: compare layout/connectivity without changing release path.

Only manifold, oppositely oriented indexed edges may be shared. Each pair is
intrinsically unfolded onto opposite sides of its common edge. No original
position, normal, UV0, index order or triangle is modified. Results are
structural predictions, never proof of Blender/Godot LOD or visual quality.
"""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import struct

from asset_factory.uv_atlas import cell_chart, grid_size
from asset_factory.uv_repair import area2, projected
from asset_factory.validate_glb import inspect, require


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def pair_layout(positions, first, second, edge):
    a, b = edge
    p, q = positions[a], positions[b]
    axis = tuple(y-x for x,y in zip(p,q))
    length = math.hypot(*axis)
    require(length>0, "zero shared edge")
    xy = {a:(0.,0.), b:(length,0.)}
    for tri, sign in ((first,1),(second,-1)):
        c = next(i for i in tri if i not in edge)
        v = tuple(y-x for x,y in zip(p,positions[c]))
        along = sum(x*y for x,y in zip(axis,v))/length
        cross = (axis[1]*v[2]-axis[2]*v[1],axis[2]*v[0]-axis[0]*v[2],axis[0]*v[1]-axis[1]*v[0])
        h = math.hypot(*cross)/length
        require(h>0, "collinear shared-edge triangle")
        xy[c] = (along, sign*h)
    lo = tuple(min(p[k] for p in xy.values()) for k in (0,1))
    span = max(max(p[k] for p in xy.values())-lo[k] for k in (0,1))
    require(span>0 and math.isfinite(span), "invalid chart span")
    return [[tuple((xy[i][k]-lo[k])/span for k in (0,1)) for i in tri] for tri in (first,second)]


def chart_groups(positions, ids):
    require(len(ids)>0 and len(ids)%3==0, "triangle indices required")
    tris = [tuple(ids[j:j+3]) for j in range(0,len(ids),3)]
    edges = defaultdict(list)
    for i,t in enumerate(tris):
        require(len(set(t))==3 and all(0<=j<len(positions) for j in t), "invalid indices")
        for a,b in zip(t,t[1:]+t[:1]):
            edges[tuple(sorted((a,b)))].append((i,a,b))
    options=[]
    for key,uses in edges.items():
        if len(uses)!=2:continue
        i,a,b=uses[0];j,c,d=uses[1]
        if (a,b)!=(d,c) or len(set(tris[i]+tris[j]))!=4:continue
        options.append((-math.dist(positions[a],positions[b]),key,i,j))
    # Long shared edges first; tie-break by exact source indices.
    used=set();groups=[]
    for _,edge,i,j in sorted(options):
        if i in used or j in used:continue
        charts=pair_layout(positions,tris[i],tris[j],edge)
        groups.append({"triangles":(i,j),"uv":charts,"edge":edge})
        used.update((i,j))
    for i,t in enumerate(tris):
        if i in used:continue
        chart=projected([positions[k] for k in t])
        groups.append({"triangles":(i,),"uv":[[tuple((v-.125)/.75 for v in row) for row in chart]],"edge":None})
    return sorted(groups,key=lambda g:g["triangles"][0])


def _min_height(packed,resolution):
    return min(abs(area2(*tri))*resolution/max(math.dist(tri[k],tri[(k+1)%3]) for k in range(3))
               for tri in packed)


def adaptive_chart(group,index,grid,resolution,ids):
    """Keep original shape when possible; otherwise blend toward a regular chart.

    This is an experimental UV2-only distortion tradeoff, not a baking approval.
    The 1.25-pixel design target is stricter than the existing 1-pixel gate.
    """
    original=pack_chart(group,index,grid,resolution)
    if _min_height(original,resolution)>=1.25:
        return original,0.,1.
    if group["edge"] is None:
        sign=area2(*group["uv"][0])
        canonical=[[(0.,0.),(1.,0.),(.5,1.)] if sign>0 else [(0.,0.),(.5,1.),(1.,0.)]]
    else:
        a,b=group["edge"]
        canonical=[]
        for ordinal,sign in zip(group["triangles"],(1,-1)):
            tri=ids[ordinal*3:ordinal*3+3]
            canonical.append([(0.,.5) if k==a else (1.,.5) if k==b else (.5,1. if sign>0 else 0.) for k in tri])
    for step in range(1,65):
        t=step/64
        blended=dict(group,uv=[[(u+(x-u)*t,v+(y-v)*t)
                              for (u,v),(x,y) in zip(old,new)]
                             for old,new in zip(group["uv"],canonical)])
        packed=pack_chart(blended,index,grid,resolution)
        if _min_height(packed,resolution)<1.25:
            continue
        check_pair(ids,group,packed)
        # Edge stretch anisotropy relative to the original shape-preserving UV2.
        ratios=[]
        for old,new in zip(original,packed):
            scale=[math.dist(new[k],new[(k+1)%3])/math.dist(old[k],old[(k+1)%3]) for k in range(3)]
            ratios.append(max(scale)/min(scale))
        return packed,t,max(ratios)
    raise ValueError("adaptive UV2 target cannot fit cell")


def pack_chart(group,index,grid,resolution):
    pad=2/resolution
    span=1/grid-2*pad
    x,y=index%grid,index//grid
    return [[(f32(x/grid+pad+u*span),f32(y/grid+pad+v*span)) for u,v in tri] for tri in group["uv"]]


def check_pair(ids,group,packed):
    if group["edge"] is None:return
    a,b=group["edge"]
    rows=[]
    for ordinal,uv in zip(group["triangles"],packed):
        rows.append(dict(zip(ids[ordinal*3:ordinal*3+3],uv)))
    require(rows[0][a]==rows[1][a] and rows[0][b]==rows[1][b], "shared UV seam after float32")
    side=[]
    for row in rows:
        c=next(i for i in row if i not in (a,b))
        side.append(area2(row[a],row[b],row[c]))
    require(side[0]*side[1]<0, "paired UV triangles overlap or degenerate")


def metrics(rows,grid,resolution):
    area=[];min_margin=math.inf;min_height=math.inf;subpixel=0
    for cell,tri in rows:
        x,y=cell%grid,cell//grid
        for u,v in tri:
            require(math.isfinite(u) and math.isfinite(v) and 0<=u<=1 and 0<=v<=1,"UV2 bounds")
            min_margin=min(min_margin,(u-x/grid)*resolution,((x+1)/grid-u)*resolution,
                           (v-y/grid)*resolution,((y+1)/grid-v)*resolution)
        a=abs(area2(*tri))/2
        require(a>1e-12,"UV2 degeneracy")
        height=2*a*resolution/max(math.dist(tri[k],tri[(k+1)%3]) for k in range(3))
        area.append(a);min_height=min(min_height,height);subpixel+=height<1
    require(min_margin>=1.999,"UV2 padding")
    return {"occupied_uv_fraction":math.fsum(area),"min_cell_margin_px":min_margin,
            "min_altitude_px":min_height,"subpixel_altitude_triangles":subpixel}


def compare_layouts(primitives,resolution=2048,*,adaptive=False):
    """Input: (positions, original index list) per primitive; no mutation."""
    primitives=list(primitives)
    count=sum(len(ids)//3 for _,ids in primitives)
    base_grid=grid_size(count,resolution)
    planned=[chart_groups(pos,ids) for pos,ids in primitives]
    chart_count=sum(len(groups) for groups in planned)
    pair_grid=grid_size(chart_count,resolution)
    base_rows=[];pair_rows=[];base_cell=pair_cell=0
    baseline_vertices=paired_vertices=original_vertices=0
    pairs=0;adjusted=0;max_stretch=1.;max_blend=0.
    for (pos,ids),groups in zip(primitives,planned):
        original_vertices+=len(set(ids))
        baseline_vertices+=len(ids)
        seen=set();mapped=set()
        for j in range(0,len(ids),3):
            uv=cell_chart([pos[i] for i in ids[j:j+3]],base_cell,base_grid,resolution)
            base_rows.append((base_cell,[tuple(f32(v) for v in p) for p in uv]))
            base_cell+=1
        for group in groups:
            if adaptive:
                packed,blend,stretch=adaptive_chart(group,pair_cell,pair_grid,resolution,ids)
                adjusted+=blend>0;max_blend=max(max_blend,blend);max_stretch=max(max_stretch,stretch)
            else:
                packed=pack_chart(group,pair_cell,pair_grid,resolution)
            check_pair(ids,group,packed)
            pairs+=group["edge"] is not None
            for ordinal,uv in zip(group["triangles"],packed):
                require(ordinal not in seen,"duplicate chart triangle")
                seen.add(ordinal)
                pair_rows.append((pair_cell,uv))
                mapped.update(zip(ids[ordinal*3:ordinal*3+3],uv))
            pair_cell+=1
        require(seen==set(range(len(ids)//3)),"missing chart triangle")
        paired_vertices+=len(mapped)
    require(base_cell==count and pair_cell==chart_count and len(pair_rows)==count,"coverage mismatch")
    return {"status":"STRUCTURAL_EXPERIMENT","triangles":count,"resolution":resolution,
            "original_indexed_vertices":original_vertices,
            "independent":{"charts":count,"grid":base_grid,"vertex_rows":baseline_vertices,
                           **metrics(base_rows,base_grid,resolution)},
            "paired":{"charts":chart_count,"grid":pair_grid,"vertex_rows":paired_vertices,
                      "shared_index_edges":pairs,**metrics(pair_rows,pair_grid,resolution)},
            "adaptive_uv2":{"enabled":adaptive,"adjusted_charts":adjusted,"max_blend":max_blend,"max_edge_stretch_anisotropy":max_stretch},
            "native_blender":"NOT_RUN","native_godot":"NOT_RUN","visual_ab":"NOT_RUN",
            "promotion":"BLOCKED"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("--source-sha256",required=True)
    parser.add_argument("--budget",type=int,required=True)
    parser.add_argument("--resolution",type=int,default=2048,choices=(1024,2048,4096))
    args=parser.parse_args()
    qa,doc,decoded=inspect(Path(args.source),args.budget)
    require(qa["sha256"]==args.source_sha256,"source hash mismatch")
    primitives=[(decoded[p["attributes"]["POSITION"]],[i[0] for i in decoded[p["indices"]]])
                for m in doc["meshes"] for p in m["primitives"]]
    result=compare_layouts(primitives,args.resolution)
    require(inspect(Path(args.source),args.budget)[0]["sha256"]==args.source_sha256,"source changed")
    print(json.dumps(dict(result,source_sha256=args.source_sha256),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
