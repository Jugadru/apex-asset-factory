"""Stable read-only authored mesh and LOD policy helpers.

Extracted verbatim from reviewed historical experimental modules; no native
capture, atlas generation, tangent rewriting or release authority.
"""
import hashlib
import json
import math
import struct

from asset_factory.validate_glb import MAX_BYTES, MAX_JSON, require, unique, reject_constant


DEFAULT_THRESHOLDS=(25.,70.,140.)
DEFAULT_HYSTERESIS=3.
LEVELS=4


def number(x):
    return type(x) in (int,float) and math.isfinite(x) and 0<=x<1e9


def validate_policy(thresholds,hysteresis):
    require(type(thresholds) in (list,tuple) and len(thresholds)==3
            and all(number(x) and x>0 for x in thresholds),"three finite positive thresholds required")
    require(number(hysteresis) and hysteresis>0 and thresholds[0]>hysteresis
            and all(b-a>2*hysteresis for a,b in zip(thresholds,thresholds[1:])),
            "overlapping hysteresis bands")


def select_level(distance,current,thresholds=DEFAULT_THRESHOLDS,hysteresis=DEFAULT_HYSTERESIS):
    validate_policy(thresholds,hysteresis)
    require(number(distance) and type(current) is int and 0<=current<LEVELS,"invalid LOD state")
    while current<LEVELS-1 and distance>=thresholds[current]+hysteresis:
        current+=1
    while current>0 and distance<=thresholds[current-1]-hysteresis:
        current-=1
    return current


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack(raw):
    require(28<=len(raw)<=MAX_BYTES,"GLB size")
    require(struct.unpack_from("<4sII",raw)==(b"glTF",2,len(raw)),"GLB header")
    n,tag=struct.unpack_from("<I4s",raw,12)
    require(tag==b"JSON" and 0<n<=MAX_JSON and n%4==0 and 28+n<=len(raw),"JSON chunk")
    doc=json.loads(raw[20:20+n],object_pairs_hook=unique,parse_constant=reject_constant)
    size,tag=struct.unpack_from("<I4s",raw,20+n)
    require(tag==b"BIN\0" and size%4==0 and 28+n+size==len(raw),"BIN chunk")
    require(len(doc["buffers"])==1 and "uri" not in doc["buffers"][0],"embedded buffer required")
    require(all("uri" not in i for i in doc["images"]),"embedded images required")
    return doc,raw[28+n:]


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


