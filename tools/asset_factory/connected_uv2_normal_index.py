"""Index-only winding intervention. No reconstructed vertex attributes."""
import itertools
import struct
import shutil
from asset_factory.authored_mesh_contract import unpack,rows
from asset_factory.build import digest
from asset_factory.legacy_authored_chain import require
from asset_factory.connected_uv2_normal import normal_probe
from asset_factory.connected_uv2_normal_winding import select_targets

RES=2048
TOL=.001

def same_face(a,b):
    return any(all(abs(x-y)<=TOL for p,q in zip(a,order) for x,y in zip(p,q))
               for order in itertools.permutations(b))

def patch(raw,owners):
    doc,original=unpack(raw)
    base=28+struct.unpack_from("<I",raw,12)[0]
    require(raw[base:base+len(original)]==original,"GLB BIN origin mismatch")
    out=bytearray(raw)
    found={key:[] for key in owners}
    for mi,mesh in enumerate(doc["meshes"]):
        for pi,prim in enumerate(mesh["primitives"]):
            uv=rows(doc,original,prim["attributes"]["TEXCOORD_1"],2)
            ai=prim["indices"]
            ids=[r[0] for r in rows(doc,original,ai,1)]
            material=doc["materials"][prim["material"]]["name"]
            for i in range(0,len(ids),3):
                coords=[(uv[j][0]*RES,(1-uv[j][1])*RES) for j in ids[i:i+3]]
                for key,owner in owners.items():
                    if material==owner["material"] and same_face(coords,owner["uv2_px"]):
                        found[key].append((mi,pi,ai,i))
    require(all(len(x)==1 for x in found.values()),"missing or ambiguous GLB triangle ownership")
    targets=[v[0] for v in found.values()]
    require(len(set(targets))==len(targets),"duplicate GLB face targets")
    changes=[]
    permitted=set()
    for mi,pi,ai,i in targets:
        acc=doc["accessors"][ai]
        view=doc["bufferViews"][acc["bufferView"]]
        fmt=struct.Struct("<"+{5121:"B",5123:"H",5125:"I"}[acc["componentType"]])
        require(acc["type"]=="SCALAR" and "sparse" not in acc and "byteStride" not in view and view["buffer"]==0,"unsupported index layout")
        # All active attributes and images must be outside the changed index view.
        for other in doc["accessors"]:
            if other is not acc and other["bufferView"]==acc["bufferView"]:
                raise ValueError("index view shared with another accessor")
        start=view.get("byteOffset",0)+acc.get("byteOffset",0)
        a=base+start+(i+1)*fmt.size
        b=a+fmt.size
        end=b+fmt.size
        require(end<=base+view.get("byteOffset",0)+view["byteLength"],"index view bounds")
        require(end<=base+len(original),"index buffer bounds")
        for vi,v in enumerate(doc["bufferViews"]):
            if vi==acc["bufferView"]:continue
            lo=base+v.get("byteOffset",0);hi=lo+v["byteLength"]
            require(end<=lo or a>=hi,"index swap overlaps other view")
        require(not permitted.intersection(range(a,end)),"overlapping swaps")
        permitted.update(range(a,end))
        left,right=bytes(out[a:b]),bytes(out[b:end])
        require(left!=right,"degenerate swap")
        out[a:b],out[b:end]=right,left
        changes.append({"mesh":mi,"primitive":pi,"accessor":ai,"triangle":i//3,
                        "absolute_offset":a,"bytes":2*fmt.size})
    require(len(out)==len(raw) and all(out[j]==raw[j] for j in range(len(raw)) if j not in permitted),"non-index mutation")
    d,after=unpack(bytes(out))
    require(d==doc,"GLB metadata mutation")
    # Independently compare every active triangle, not just the byte windows.
    wanted={(mi,pi,i) for mi,pi,_,i in targets}
    for mi,mesh in enumerate(doc["meshes"]):
        for pi,prim in enumerate(mesh["primitives"]):
            old=rows(doc,original,prim["indices"],1)
            new=rows(d,after,prim["indices"],1)
            for i in range(0,len(old),3):
                expect=[old[i],old[i+2],old[i+1]] if (mi,pi,i) in wanted else old[i:i+3]
                require(list(new[i:i+3])==list(expect),"unexpected triangle mutation")
    return bytes(out),changes

def index_probe(args,w,source,triangles,sha,baseline):
    require(digest(source)==sha,"index source mismatch")
    audit=baseline["normal"]["hemisphere_audit"]
    ids=select_targets(audit)
    if not ids:
        return {"status":"NOT_NEEDED","promotion":"BLOCKED"}
    owners={}
    for rec in audit["records"]:
        owner=rec["owners"][0]
        key=owner["polygon"]
        require(key not in owners or owners[key]["uv2_px"]==owner["uv2_px"],"owner drift")
        owners[key]=owner
    require(sorted(owners)==ids,"incomplete target coverage")
    w.mkdir()
    control=w/"control.glb"
    shutil.copyfile(source,control)
    require(digest(control)==sha,"control bytes drift")
    raw=source.read_bytes()
    changed,swaps=patch(raw,owners)
    candidate=w/"candidate.glb"
    with candidate.open("xb") as f:f.write(changed)
    candidate_sha=digest(candidate)
    ctrl=normal_probe(args,w/"control",control,triangles,sha,True)
    cand=normal_probe(args,w/"candidate",candidate,triangles,candidate_sha,True)
    # Ignore only the outer repeat flag; both receipts come from the same native diagnostic.
    control_exact=ctrl==baseline
    coverage_equal=all(cand["coverage"][k]==baseline["coverage"][k] for k in
        ("interior_pixels","covered_pixels","raw_sha256","png_sha256","missing_interior_pixels"))
    status="INCONCLUSIVE" if not control_exact or not coverage_equal else (
        "PASS" if cand["normal"]["negative_z_pixels"]==0 else "FAIL")
    require(digest(source)==digest(control)==sha and digest(candidate)==candidate_sha,"probe input drift")
    return {"status":status,"control_exact":control_exact,"coverage_exact":coverage_equal,
            "source_sha256":sha,"candidate_sha256":candidate_sha,"swaps":swaps,
            "baseline_negative_z_pixels":baseline["normal"]["negative_z_pixels"],
            "candidate_negative_z_pixels":cand["normal"]["negative_z_pixels"],
            "candidate_max_flat_angle_deg":cand["normal"]["max_flat_angle_deg"],
            "candidate_normal_png_sha256":cand["normal"]["png_sha256"],
            "candidate_repeat":cand["repeat"],"promotion":"BLOCKED",
            "scope":"index-only disposable GLB; visual/topology qualification NOT_RUN"}
