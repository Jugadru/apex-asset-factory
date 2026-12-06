"""Fail-closed archival UV0 recovery; never changes procedural originals."""
import hashlib
import json
from pathlib import Path
from asset_factory.build import HERE,digest
from asset_factory.validate_glb import inspect
from asset_factory.connected_uv2_uv0_history import uv_offsets
from asset_factory.legacy_authored_chain import require

HISTORICAL="17a064ed89c3e863c1eee7931bce8b5a8ff9ee92f53390c2a401e8ce652c4f0f"
LOCK=HERE/"historical_2012_lod1_uv0_lock.json"

def reconstruct(raw,mapping,lock):
    require(lock["schema"]==1 and lock["expected_sha256"]==HISTORICAL,"historical lock identity")
    masked=bytearray(raw)
    for off in mapping:masked[off:off+4]=b"\0"*4
    require(hashlib.sha256(masked).hexdigest()==lock["masked_layout_sha256"],"non-UV layout drift")
    data=bytearray(raw);seen=set();changed=[]
    for row in lock["words"]:
        off=row["offset"]
        require(type(off) is int and off in mapping and off not in seen and list(mapping[off])==row["corner"],
                "historical UV offset identity")
        seen.add(off)
        old=raw[off:off+4].hex();new=row["historical"]
        require(old in row["observed"] and new in row["observed"],"unobserved UV variant")
        bits=bytes.fromhex(new)
        require(len(bits)==4,"float32 length")
        if old!=new:
            data[off:off+4]=bits;changed.append({"offset":off,"corner":row["corner"],"before":old,"after":new})
    require(hashlib.sha256(data).hexdigest()==HISTORICAL,"historical SHA-256 not reproduced")
    return bytes(data),changed

def restore(source,output,budget):
    original=digest(source);raw,mapping=uv_offsets(source,budget)
    data,changed=reconstruct(raw,mapping,json.loads(LOCK.read_text()))
    require(not output.exists() and not output.is_symlink(),"new archival copy required")
    with output.open("xb") as f:f.write(data)
    qa,_,_=inspect(output,budget)
    require(qa["sha256"]==HISTORICAL and digest(source)==original,"archival copy validation failed")
    return {"status":"PASS","source_sha256":original,"historical_sha256":qa["sha256"],
            "lock_sha256":digest(LOCK),"changed_words":changed,"triangles":qa["triangles"],
            "scope":"exact archival copy only; procedural determinism not qualified","promotion":"BLOCKED"}

def verify_pair(source,recovered,budget):
    """Require exact reconstruction from a validated source, not fabricated receipts."""
    before=digest(source)
    raw,mapping=uv_offsets(source,budget)
    data,_=reconstruct(raw,mapping,json.loads(LOCK.read_text()))
    qa,_,_=inspect(recovered,budget)
    require(qa["sha256"]==HISTORICAL and recovered.read_bytes()==data and digest(source)==before,
            "recovered source provenance mismatch")
