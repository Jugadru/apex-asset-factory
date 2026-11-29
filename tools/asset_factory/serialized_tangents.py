"""Experimental append-only explicit GLB tangents from Godot prepack MikkTSpace.

Only run on internally built PBR GLBs. No original geometry, UV, images or
materials are rewritten. Reject ambiguous matches and conflicting vertex tangents.
"""
from collections import defaultdict
from copy import deepcopy
import math
import struct

from asset_factory.material_factory import glb
from asset_factory.visual_isolation import unpack, sha
from asset_factory.validate_glb import require, MAX_BYTES


def f32(x):
    return struct.unpack("<f",struct.pack("<f",x))[0]


def rows(doc,buf,index,width):
    a=doc["accessors"][index];v=doc["bufferViews"][a["bufferView"]]
    require("sparse" not in a and not a.get("normalized",False),"unsupported accessor")
    typ=a["componentType"]
    require((typ==5126 and a["type"]=="VEC"+str(width)) or
            (width==1 and typ in (5121,5123,5125) and a["type"]=="SCALAR"),"accessor type")
    fmt=struct.Struct("<"+{5121:"B",5123:"H",5125:"I",5126:"f"}[typ]*width)
    start=v.get("byteOffset",0)+a.get("byteOffset",0)
    stride=v.get("byteStride",fmt.size)
    count=a["count"]
    require(type(count) is int and count>0 and start>=0 and stride>=fmt.size and
            start+(count-1)*stride+fmt.size<=v.get("byteOffset",0)+v["byteLength"]<=len(buf),"accessor range")
    return [fmt.unpack_from(buf,start+i*stride) for i in range(count)]


def geometry(doc,buf,prim):
    a=prim["attributes"]
    p,n,u=(rows(doc,buf,a[k],w) for k,w in (("POSITION",3),("NORMAL",3),("TEXCOORD_0",2)))
    require(len(p)==len(n)==len(u),"attribute counts")
    ids=[r[0] for r in rows(doc,buf,prim["indices"],1)]
    require(len(ids)%3==0 and all(0<=i<len(p) for i in ids),"indices")
    return [x+y+z for x,y,z in zip(p,n,u)],ids


def match(keys,ids,native):
    """Match full triangle corner signatures; winding/order may change on import."""
    received=native["rows"];indices=native["indices"]
    require(len(indices)==len(ids) and len(indices)%3==0,"native corner count")
    require(all(type(r) is list and len(r)==12 and all(type(x) in (int,float) and math.isfinite(x) for x in r) for r in received),"native rows")
    require(all(type(i) is int and 0<=i<len(received) for i in indices),"native indices")
    lookup={}
    for j in range(0,len(indices),3):
        v=[tuple(f32(x) for x in received[i]) for i in indices[j:j+3]]
        tangents={r[:8]:r[8:] for r in v}
        require(len(tangents)==3,"ambiguous triangle corners")
        sig=tuple(sorted(tangents))
        if sig in lookup:
            require(lookup[sig][0]==tangents,"ambiguous duplicate triangle")
            lookup[sig][1]+=1
        else:lookup[sig]=[tangents,1]
    assigned={}
    for j in range(0,len(ids),3):
        tri=ids[j:j+3];sig=tuple(sorted(keys[i] for i in tri))
        require(sig in lookup and lookup[sig][1]>0,"native corner signature mismatch")
        values,count=lookup[sig];lookup[sig][1]-=1
        for i in tri:
            t=values[keys[i]]
            require(abs(math.hypot(*t[:3])-1)<=.005 and abs(sum(x*y for x,y in zip(t[:3],keys[i][3:6])))<=.005 and abs(t[3])==1,"invalid tangent")
            require(assigned.setdefault(i,t)==t,"conflicting source tangents on vertex")
    require(all(x[1]==0 for x in lookup.values()) and len(assigned)==len(keys),"unmatched native triangles or unused vertices")
    return [assigned[i] for i in range(len(keys))]


def append_tangents(raw,reference_raw,native):
    doc,buf=unpack(raw);ref,ref_buf=unpack(reference_raw)
    require(len(doc["meshes"])==len(ref["meshes"])==len(native),"mesh coverage")
    require(doc["nodes"]==ref["nodes"] and doc["materials"]==ref["materials"],"metadata mismatch")
    out=deepcopy(doc);payload=bytearray(buf);total=0
    for m,(src,dst,nm) in enumerate(zip(ref["meshes"],doc["meshes"],native)):
        require(src.get("name")==dst.get("name") and len(src["primitives"])==len(dst["primitives"])==len(nm),"surface coverage")
        for s,(rp,cp,receipt) in enumerate(zip(src["primitives"],dst["primitives"],nm)):
            require(rp["material"]==cp["material"] and "TANGENT" not in cp["attributes"],"primitive binding")
            rk,ri=geometry(ref,ref_buf,rp);ck,ci=geometry(doc,buf,cp)
            require(len(ri)==len(ci) and all(rk[i]==ck[j] for i,j in zip(ri,ci)),"original corner drift")
            rt=match(rk,ri,receipt)
            mapped={}
            for i,j in zip(ri,ci):
                require(mapped.setdefault(j,rt[i])==rt[i],"candidate tangent conflict")
            require(len(mapped)==len(ck),"candidate vertex coverage")
            start=len(payload)
            for j in range(len(ck)):payload.extend(struct.pack("<4f",*mapped[j]))
            view=len(out["bufferViews"]);access=len(out["accessors"])
            out["bufferViews"].append({"buffer":0,"byteOffset":start,"byteLength":len(ck)*16,"target":34962})
            out["accessors"].append({"bufferView":view,"componentType":5126,"count":len(ck),"type":"VEC4"})
            out["meshes"][m]["primitives"][s]["attributes"]["TANGENT"]=access
            total+=len(ck)
    out["buffers"][0]["byteLength"]=len(payload)
    result=glb(out,payload)
    require(len(result)<=MAX_BYTES,"tangent GLB budget")
    actual,binary=unpack(result)
    require(actual==out and binary[:len(buf)]==buf and binary==payload,"append-only invariant")
    # Strip only the new bindings/records, proving all existing JSON is unchanged.
    check=deepcopy(actual)
    for mesh in check["meshes"]:
        for prim in mesh["primitives"]:del prim["attributes"]["TANGENT"]
    check["accessors"]=check["accessors"][:len(doc["accessors"])]
    check["bufferViews"]=check["bufferViews"][:len(doc["bufferViews"])]
    check["buffers"]=doc["buffers"]
    require(check==doc,"non-tangent JSON drift")
    return result,{"status":"STRUCTURAL_PASS","sha256":sha(result),"parent_sha256":sha(raw),
                   "reference_sha256":sha(reference_raw),"tangent_rows":total,
                   "original_binary_prefix":"EXACT","promotion":"BLOCKED"}
