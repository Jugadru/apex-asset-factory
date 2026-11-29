"""Native UV correspondence for experimental paired charts, separate from release QA.

A trusted serialized export determines the expected cell membership. Native
triangles may reorder, but every cell must match bijectively under a single
per-corner permutation of both UV layers. Exact shared endpoints and opposite
half-planes prove absence of positive-area overlap within each paired cell.
"""
import argparse
from collections import defaultdict
from itertools import permutations
import json
import math
from pathlib import Path

from asset_factory.native_uv_audit import TOLERANCE, source_triangles
from asset_factory.paired_atlas_export import verify_export, _plan
from asset_factory.uv_repair import area2
from asset_factory.validate_glb import inspect, require, MAX_BYTES


def _cell(tri, grid):
    uv=[r[2:] for r in tri]
    require(all(0<=v<=1 for p in uv for v in p),"native UV2 bounds")
    col,row=(int(sum(p[k] for p in uv)/3*grid) for k in range(2))
    require(0<=col<grid and 0<=row<grid,"native UV2 cell bounds")
    return row*grid+col


def _rows(tri, flip_v):
    require(type(tri) is list and len(tri)==3 and all(
        type(r) in (tuple,list) and len(r)==4 and all(
        type(v) in (int,float) and math.isfinite(v) for v in r) for r in tri),
        "native UV data")
    return [(r[0],1-r[1] if flip_v else r[1],r[2],1-r[3] if flip_v else r[3]) for r in tri]


def _error(expected, actual):
    return min((tuple(max(abs(actual[k][j]-expected[order[k]][j])
                    for k in range(3) for j in dims) for dims in ((0,1),(2,3)))
                for order in permutations(range(3))),key=lambda x:(max(x),x))


def _shared_edge(triangles):
    a,b=({tuple(r[2:]) for r in t} for t in triangles)
    common=a&b
    require(len(common)==2 and len(a)==len(b)==3,"native paired UV shared edge split")
    p,q=sorted(common)
    u=next(iter(a-common));v=next(iter(b-common))
    require(area2(p,q,u)*area2(p,q,v)<0,"native paired UV overlap or degeneracy")


def compare(expected, cells, grid, actual, resolution, flip_v=False, tolerance=TOLERANCE):
    require(type(flip_v) is bool and 0<tolerance<=TOLERANCE,"invalid precision policy")
    require(type(grid) is int and grid>0 and type(resolution) is int and
            resolution in (1024,2048,4096) and resolution/grid>4,"invalid atlas grid")
    expected=list(expected);cells=list(cells)
    require(expected and len(cells)==len(expected) and type(actual) is list
            and len(actual)==len(expected),"native triangle count")
    e=defaultdict(list);a=defaultdict(list)
    for tri,cell in zip(expected,cells):
        require(type(cell) is int and 0<=cell<grid*grid and _cell(tri,grid)==cell,
                "invalid expected chart")
        e[cell].append(tri)
    require(set(e)==set(range(len(e))) and all(1<=len(t)<=2 for t in e.values()),"invalid expected cell coverage")
    for tri in actual:
        rows=_rows(tri,flip_v)
        cell=_cell(rows,grid)
        require(cell in e and len(a[cell])<len(e[cell]),"native UV2 missing or duplicate triangle")
        a[cell].append(rows)
    require(set(a)==set(e) and all(len(a[k])==len(e[k]) for k in e),"native UV2 coverage")
    max0=max2=0.;margin=math.inf;minimum_altitude=math.inf
    subpixel=0;small_area=0;areas=[];pairs=0
    for cell,targets in e.items():
        imported=a[cell]
        # Solve the complete one-to-one assignment, not independent nearest matches.
        options=[]
        for order in permutations(range(len(targets))):
            errors=[_error(targets[j],imported[i]) for i,j in enumerate(order)]
            if all(max(x)<=tolerance for x in errors):
                options.append(errors)
        require(len(options)==1,"native UV corner drift or ambiguous chart correspondence")
        for e0,e2 in options[0]:
            max0=max(max0,e0);max2=max(max2,e2)
        if len(targets)==2:
            _shared_edge(targets)
            _shared_edge(imported)
            pairs+=1
        col,row=cell%grid,cell//grid
        for tri in imported:
            uv=[r[2:] for r in tri]
            for u,v in uv:
                margin=min(margin,(u-col/grid)*resolution,((col+1)/grid-u)*resolution,
                           (v-row/grid)*resolution,((row+1)/grid-v)*resolution)
            require(margin>=2-(tolerance*resolution+.001),"native UV2 padding")
            area=abs(area2(*uv))
            require(area>1e-12,"native UV2 degeneracy")
            height=area*resolution/max(math.dist(uv[k],uv[(k+1)%3]) for k in range(3))
            minimum_altitude=min(minimum_altitude,height)
            subpixel+=height<1
            small_area+=area*resolution**2/2<1
            areas.append(area/2)
    return {"status":"PASS","triangles":len(expected),"charts":len(e),"paired_charts":pairs,
            "uv0_max_abs_delta":max0,"uv2_max_abs_delta":max2,"tolerance":tolerance,
            "min_cell_margin_px":margin,"min_altitude_px":minimum_altitude,
            "subpixel_altitude_triangles":subpixel,"subpixel_area_triangles":small_area,
            "occupied_uv_fraction":math.fsum(areas),"uv2_overlap":"PASS","v_flipped":flip_v,
            "precision_gate":"PASS" if subpixel==0 else "FAIL","promotion":"BLOCKED"}


def verify_import(original, candidate, receipt, source_sha, candidate_sha, budget, resolution, flip_v=False, *, adaptive=False):
    export=verify_export(original,candidate,source_sha,budget,resolution,adaptive=adaptive)
    require(export["sha256"]==candidate_sha,"candidate hash mismatch")
    _,source_doc,source_dec=inspect(original,budget)
    grid,plan=_plan(source_doc,source_dec,resolution,adaptive=adaptive)
    qa,doc,dec=inspect(candidate,budget,allow_uv2=True)
    require(qa["sha256"]==candidate_sha,"candidate changed")
    require(len({n["mesh"] for n in doc["nodes"] if "mesh" in n})==
            sum("mesh" in n for n in doc["nodes"]),"shared mesh instances unsupported for native global atlas")
    p=Path(receipt)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_BYTES,"native UV receipt missing or oversized")
    result=compare(source_triangles(doc,dec),[c for _,_,cells,_ in plan for c in cells],
                   grid,json.loads(p.read_text()),resolution,flip_v)
    require(inspect(candidate,budget,allow_uv2=True)[0]["sha256"]==candidate_sha
            and inspect(original,budget)[0]["sha256"]==source_sha,"asset changed")
    return dict(result,source_sha256=source_sha,candidate_sha256=candidate_sha,
                receipt_provenance="CALLER_SUPPLIED")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("original");p.add_argument("candidate");p.add_argument("receipt")
    p.add_argument("--source-sha256",required=True);p.add_argument("--candidate-sha256",required=True)
    p.add_argument("--budget",type=int,required=True)
    p.add_argument("--resolution",type=int,choices=(1024,2048,4096),default=2048)
    p.add_argument("--flip-v",action="store_true")
    a=p.parse_args()
    result=verify_import(a.original,a.candidate,a.receipt,a.source_sha256,a.candidate_sha256,a.budget,a.resolution,a.flip_v)
    print(json.dumps(result,indent=2,allow_nan=False))
    return int(result["precision_gate"]!="PASS")


if __name__=="__main__":
    raise SystemExit(main())
