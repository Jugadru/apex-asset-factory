"""Opt-in export of connected pair charts; never replaces the release atlas.

The serialized GLB is checked against the exact source and chart plan.
The structural receipt is not evidence of native LODs, baking or visual parity.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import struct

from asset_factory.material_factory import glb, generate
from asset_factory.paired_atlas_experiment import (
    chart_groups, pack_chart, check_pair, compare_layouts, metrics, adaptive_chart,
)
from asset_factory.uv_atlas import ATTRS, grid_size
from asset_factory.validate_glb import inspect, require, MAX_BYTES


def _primitives(doc):
    return [p for m in doc["meshes"] for p in m["primitives"]]


def _plan(doc, decoded, resolution, *, adaptive=False):
    parts=[]
    for prim in _primitives(doc):
        ids=[r[0] for r in decoded[prim["indices"]]]
        pos=decoded[prim["attributes"]["POSITION"]]
        groups=chart_groups(pos,ids)
        parts.append((ids,pos,groups))
    grid=grid_size(sum(len(g) for _,_,g in parts),resolution)
    cell=0
    planned=[]
    for ids,pos,groups in parts:
        uv=[None]*len(ids)
        cells=[None]*(len(ids)//3)
        for group in groups:
            packed=adaptive_chart(group,cell,grid,resolution,ids)[0] if adaptive else pack_chart(group,cell,grid,resolution)
            check_pair(ids,group,packed)
            for ordinal,coords in zip(group["triangles"],packed):
                require(cells[ordinal] is None,"duplicate planned triangle")
                cells[ordinal]=cell
                uv[3*ordinal:3*ordinal+3]=coords
            cell+=1
        require(all(v is not None for v in uv+cells),"incomplete plan")
        planned.append((ids,uv,cells,groups))
    return grid,planned


def _encode(doc, decoded, planned):
    output=deepcopy(doc)
    output["accessors"]=[]
    output["bufferViews"]=[]
    data=bytearray()
    def put(rows,ctype,kind,target):
        data.extend(b"\0"*((-len(data))%4))
        start=len(data)
        fmt=struct.Struct("<"+{5126:"f",5123:"H",5125:"I"}[ctype]*len(rows[0]))
        for row in rows:
            data.extend(fmt.pack(*row))
        view=len(output["bufferViews"])
        output["bufferViews"].append(dict(buffer=0,byteOffset=start,
            byteLength=len(data)-start,target=target))
        accessor=dict(bufferView=view,componentType=ctype,count=len(rows),type=kind)
        if kind=="VEC3":
            accessor.update(min=[min(r[k] for r in rows) for k in range(3)],
                            max=[max(r[k] for r in rows) for k in range(3)])
        idx=len(output["accessors"])
        output["accessors"].append(accessor)
        return idx
    for src,dst,(ids,uv,_,_) in zip(_primitives(doc),_primitives(output),planned):
        rows=[[] for _ in range(4)]
        remap={};indices=[]
        original=[decoded[src["attributes"][k]] for k in ATTRS]
        for old,coord in zip(ids,uv):
            key=(old,coord)
            if key not in remap:
                remap[key]=len(rows[0])
                for arr,source in zip(rows,original):
                    arr.append(source[old])
                rows[3].append(coord)
            indices.append((remap[key],))
        dst["attributes"]={k:put(r,5126,kind,34962)
            for k,r,kind in zip((*ATTRS,"TEXCOORD_1"),rows,("VEC3","VEC3","VEC2","VEC2"))}
        dst["indices"]=put(indices,5123 if len(rows[0])<=65536 else 5125,"SCALAR",34963)
    output["buffers"][0]["byteLength"]=len(data)
    return glb(output,data)


def verify_export(source, candidate, source_sha, budget, resolution=2048, *, adaptive=False):
    before,doc,decoded=inspect(source,budget)
    require(before["sha256"]==source_sha,"source hash mismatch")
    after,ad,ax=inspect(candidate,budget,allow_uv2=True)
    require(before["triangles"]==after["triangles"],"triangle count drift")
    for k in ("asset","nodes","scenes","scene","materials"):
        require(doc[k]==ad[k],"metadata drift: "+k)
    require(len(doc["meshes"])==len(ad["meshes"]),"mesh count drift")
    for a,b in zip(doc["meshes"],ad["meshes"]):
        require(a.get("name")==b.get("name") and len(a["primitives"])==len(b["primitives"]),"mesh drift")
    grid,planned=_plan(doc,decoded,resolution,adaptive=adaptive)
    rows=[];vertex_rows=0;shared_edges=0
    primitives=[]
    for src,dst,(old_ids,expected,cells,groups) in zip(_primitives(doc),_primitives(ad),planned):
        require(src["material"]==dst["material"] and src.get("mode",4)==dst.get("mode",4),"primitive drift")
        new_ids=[r[0] for r in ax[dst["indices"]]]
        require(len(old_ids)==len(new_ids),"corner count drift")
        for k in ATTRS:
            a=decoded[src["attributes"][k]];b=ax[dst["attributes"][k]]
            require(all(a[i]==b[j] for i,j in zip(old_ids,new_ids)),"corner drift: "+k)
        uv=ax[dst["attributes"]["TEXCOORD_1"]]
        corners=[uv[i] for i in new_ids]
        require(corners==expected,"serialized UV2 differs from chart plan")
        # Prove exact index sharing for each (original index, new UV) pair and
        # reject accidental welding of unrelated source vertices.
        forward={};reverse={}
        for old,new,coord in zip(old_ids,new_ids,corners):
            key=(old,coord)
            require(forward.setdefault(key,new)==new,"planned shared vertex split")
            require(reverse.setdefault(new,key)==key,"unexpected vertex weld")
        require(len(reverse)==len(uv),"unused exported vertex rows")
        vertex_rows+=len(uv)
        for ordinal,cell in enumerate(cells):
            rows.append((cell,corners[3*ordinal:3*ordinal+3]))
        for g in groups:
            if g["edge"] is not None:
                packed=[corners[3*i:3*i+3] for i in g["triangles"]]
                check_pair(old_ids,g,packed)
                shared_edges+=1
        primitives.append((decoded[src["attributes"]["POSITION"]],old_ids))
    measured=metrics(rows,grid,resolution)
    comparison=compare_layouts(primitives,resolution,adaptive=adaptive)
    require(vertex_rows==comparison["paired"]["vertex_rows"] and shared_edges==comparison["paired"]["shared_index_edges"],"serialized topology differs from prediction")
    for key,value in measured.items():
        require(value==comparison["paired"][key],"serialized metric drift: "+key)
    require(inspect(source,budget)[0]["sha256"]==source_sha,"source changed")
    return dict(comparison,status="STRUCTURAL_EXPORT_VERIFIED",source_sha256=source_sha,
                sha256=after["sha256"],bytes=after["bytes"],corner_geometry="EXACT",
                uv0="EXACT",serialized_vertex_rows=vertex_rows,
                uv2_overlap="PASS",overlap_scope="unique mesh primitives; exclusive cells and paired shared edges",
                baking_readiness="NOT_RUN")


def export_paired(source, output, source_sha, budget, resolution=2048, *, adaptive=False):
    p=Path(output).absolute()
    require(not p.exists() and not p.is_symlink() and p.suffix==".glb"
            and p.parent.resolve()==p.parent,"new regular GLB required")
    before,doc,decoded=inspect(source,budget)
    require(before["sha256"]==source_sha,"source hash mismatch")
    _,planned=_plan(doc,decoded,resolution,adaptive=adaptive)
    raw=_encode(doc,decoded,planned)
    require(len(raw)<=MAX_BYTES,"GLB size budget")
    with p.open("xb") as f:
        f.write(raw)
    return verify_export(source,p,source_sha,budget,resolution,adaptive=adaptive)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("output")
    parser.add_argument("--source-sha256",required=True)
    parser.add_argument("--budget",type=int,required=True)
    parser.add_argument("--resolution",type=int,choices=(1024,2048,4096),default=2048)
    parser.add_argument("--pbr-output")
    parser.add_argument("--size",type=int,choices=(256,512),default=256)
    args=parser.parse_args()
    result=export_paired(args.source,args.output,args.source_sha256,args.budget,args.resolution)
    if args.pbr_output:
        # Original UV0 material sampling and original deterministic maps.
        result["pbr"]=generate(args.output,result["sha256"],args.pbr_output,
            args.budget,args.size,True,uv_atlas=True)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
