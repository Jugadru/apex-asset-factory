"""Rehydrate previously observed raw UV0 bytes, never overwrite originals.

The 2012 source is an archived byte-exact observation, not the older
historical approval target. Endurance observations are authenticated by
their complete raw and repaired hashes before being added to the pool.
"""
import hashlib
import json
from asset_factory.build import HERE,digest
from asset_factory.validate_glb import inspect
from asset_factory.connected_uv2_uv0_history import uv_offsets
from asset_factory.legacy_authored_chain import require
from asset_factory.uv_repair import repair
from asset_factory.connected_uv2_historical_uv0_lock import LOCK,reconstruct

SOURCE_2012="b245130d6c18aa9fd5bc1106e82606386967e390674b9a9a8e1ba5e890752f03"
# Archive 15963233607, SHA256 d8ee4a28ee02eda34793910405bd20a4d0d92dc95c0b7bd055c55dc9bf90bdbf.
# Eight words different from historical-exact.glb, observed in four archived GLBs.
WORDS_2012={**{195320+8*i:"46171d3f" for i in range(4)},
            **{234544+8*i:"40bbc03e" for i in range(4)}}

def restore_2012(source,out,budget):
    raw,mapping=uv_offsets(source,budget)
    lock=json.loads(LOCK.read_text())
    historical,_=reconstruct(raw,mapping,lock)
    observed={r["offset"]:r for r in lock["words"]}
    candidate=bytearray(historical)
    for off,word in WORDS_2012.items():
        require(off in mapping and word in observed[off]["observed"],"unobserved 2012 word")
        candidate[off:off+4]=bytes.fromhex(word)
    require(hashlib.sha256(candidate).hexdigest()==SOURCE_2012,"2012 archival source hash")
    with out.open("xb") as f:f.write(candidate)
    qa,_,_=inspect(out,budget)
    require(qa["sha256"]==SOURCE_2012 and digest(source)==hashlib.sha256(raw).hexdigest(),"2012 source identity")
    return {"status":"PASS","source_sha256":digest(source),"archival_sha256":SOURCE_2012,
            "archive":15963233607,"promotion":"BLOCKED"}

# Run 47977774003, artifact 16132679391, SHA256
# d060fe2a1cda144d111f4ce8501f709aea1aafd6efbf354ed05f1dfda52a0cbb.
BASE="0a60ca3d2fd3e15c44354919ff0546bda62825382fc2232ac827a6c3ee11022f"
GROUPS=(
 ("Mirror_L","paint",44,1,"5f13423f","6013423f"),
 ("RearDiffuser","carbon",44,1,"c3f5403f","c2f5403f"),
 ("SideSkirt_L","carbon",76,0,"af44c63e","b044c63e"),
 ("SideSkirt_R","carbon",76,0,"af44c63e","b044c63e"),
 ("Taillight_L","tail",76,0,"88bfcb3e","89bfcb3e"),
 ("Taillight_R","tail",84,1,"c661ee3e","c861ee3e"),
)
VARIANTS=(
 ("prior-default-b",(0,1,2,3,4,5),"e18cf7bcd4c838f7f6751760a7d9dfdcadd454b321c16213abb881402c683be1","07ac9862f8672bc7784dc0c6089bd4a2bb16a1803c3f932ae90f6dc909875f82"),
 ("prior-serial-a",(0,1,3,5),"cc50fb18798a0e25fdd5ff8ee53af69d4e48b85c064f1528db66564f3cf237d4","fb966c54dccb95a23a73f5728e322a12fb4aeebc56a08295466f01a10bab929a"),
 ("prior-serial-b",(0,1,2,3,5),"3e8cb87279f6baaedd0fe62cc41dee2f77a3556e58bbe7d4c10a9ac2b8a99e93","9baf32894fe83c2dc8cba109395bf5590f8639e1a4b72f1d4e708a91e1f1ce45"),
)

def reverse_endurance_anchor(raw,offsets,groups):
    """Invert only a complete, already authenticated historical observation."""
    candidate=bytearray(raw)
    for i,(node,mat,start,axis,before,after) in enumerate(GROUPS):
        for row in range(start,start+4):
            off=offsets[(node,mat,row,axis)]
            require(raw[off:off+4].hex()==(after if i in groups else before),
                    "prior variant word drift")
            candidate[off:off+4]=bytes.fromhex(before)
    return bytes(candidate)


def named_uv_offsets(path,budget):
    raw,mapping=uv_offsets(path,budget)
    _,doc,_=inspect(path,budget)
    offsets={(node,doc["materials"][mat]["name"],row,axis):off
             for off,(node,mat,row,axis) in mapping.items()}
    require(len(offsets)==len(mapping),"UV mapping not unique")
    return raw,offsets


def restore_endurance_observations(paths,loc,budget):
    base=next((p for p in paths.values() if digest(p)==BASE),None)
    anchor_receipt={"mode":"DIRECT","sha256":BASE}
    if base is None:
        known={target:(name,groups) for name,groups,target,_ in VARIANTS}
        for label,path in paths.items():
            sha=digest(path)
            if sha not in known:continue
            name,groups=known[sha]
            raw,offsets=named_uv_offsets(path,budget)
            payload=reverse_endurance_anchor(raw,offsets,groups)
            require(hashlib.sha256(payload).hexdigest()==BASE,"inverse anchor hash mismatch")
            base=loc/"prior-anchor.glb"
            with base.open("xb") as f:f.write(payload)
            qa,_,_=inspect(base,budget)
            require(qa["sha256"]==BASE and digest(base)==BASE and digest(path)==sha,
                    "inverse anchor inspection or source drift")
            anchor_receipt={"mode":"INVERSE_EXACT","source":label,"variant":name,
                            "source_sha256":sha,"sha256":BASE}
            break
    if base is None:return {},{"status":"BLOCKED","reason":"prior raw anchor unavailable"}
    raw,offsets=named_uv_offsets(base,budget)
    # The anchor is an observed raw/repaired pair from run 48088599595,
    # not just a seed for other observations. Include it in the search pool.
    anchor_pre="db7a6ee6d0e2eab30af2aeb727746605d45900120d044113532a75b9ee93dae9"
    repaired_anchor=loc/"prior-anchor-repaired.glb"
    rr=repair(base,repaired_anchor,BASE,budget)
    require(rr["sha256"]==anchor_pre and digest(repaired_anchor)==anchor_pre,
            "prior anchor repaired observation hash mismatch")
    recovered={"prior-anchor":repaired_anchor}
    receipts=[{"name":"prior-anchor","raw_sha256":BASE,"pre_atlas_sha256":anchor_pre}]
    for name,groups,target,pre in VARIANTS:
        candidate=bytearray(raw)
        for i in groups:
            node,mat,start,axis,before,after=GROUPS[i]
            for row in range(start,start+4):
                off=offsets[(node,mat,row,axis)]
                require(raw[off:off+4].hex()==before,"prior observation anchor word drift")
                candidate[off:off+4]=bytes.fromhex(after)
        require(hashlib.sha256(candidate).hexdigest()==target,"prior observation hash mismatch")
        out=loc/(name+".glb")
        with out.open("xb") as f:f.write(candidate)
        qa,_,_=inspect(out,budget)
        require(qa["sha256"]==target,"prior observation inspection")
        repaired=loc/(name+"-repaired.glb")
        rr=repair(out,repaired,target,budget)
        require(rr["sha256"]==pre,"prior repaired observation hash mismatch")
        recovered[name]=repaired;receipts.append({"name":name,"raw_sha256":target,"pre_atlas_sha256":pre})
    require(digest(base)==BASE,"prior observation anchor mutation")
    return recovered,{"status":"PASS","artifact":16132679391,"anchor":anchor_receipt,"observations":receipts}
