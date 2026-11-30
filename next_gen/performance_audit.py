"""Read-only comparison of matched LOD0/explicit benchmark aggregates.

Not a new measurement, a GPU profiler, or a promotion gate.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

FIELDS=("p50_ms","p95_ms","reported_video_bytes","reported_texture_bytes",
        "reported_buffer_bytes","draw_calls","primitives","peak_rss_kib")
FAMILIES=("gt","monoposto-2012","monoposto-moderno")

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate key: "+k)
        result[k]=v
    return result

def analyze(data):
    if type(data) is not dict or set(data)!=set(FAMILIES):
        raise ValueError("expected all three Next-Gen families")
    results={}
    for family in FAMILIES:
        modes=data[family]
        if type(modes) is not dict or set(modes)!={"lod0","explicit"}:
            raise ValueError("expected paired benchmark modes")
        for mode in modes.values():
            if type(mode) is not dict or set(mode)!=set(FIELDS):
                raise ValueError("missing or unknown measurement")
            for k,v in mode.items():
                if type(v) not in (int,float) or not 0<v<1e15 or not math.isfinite(v):
                    raise ValueError("invalid metric: "+k)
            if mode["p95_ms"]<mode["p50_ms"]:
                raise ValueError("invalid percentile ordering")
        a,b=modes["lod0"],modes["explicit"]
        delta={k:round(100*(b[k]-a[k])/a[k],6) for k in FIELDS}
        results[family]={"delta_percent":delta,
            "p50_ms":{"lod0":a["p50_ms"],"explicit":b["p50_ms"]},
            "p95_ms":{"lod0":a["p95_ms"],"explicit":b["p95_ms"]},
            "draw_calls":{"lod0":a["draw_calls"],"explicit":b["draw_calls"]},
            "primitives":{"lod0":a["primitives"],"explicit":b["primitives"]},
            "primitive_reduction":b["primitives"]<a["primitives"],
            "p50_improved":b["p50_ms"]<a["p50_ms"],
            "p95_improved":b["p95_ms"]<a["p95_ms"]}
    return {"scope":"existing 40-car lab aggregates; no new benchmark",
            "families":results,
            "all_families_reduce_primitives":all(r["primitive_reduction"] for r in results.values()),
            "all_families_improve_p50":all(r["p50_improved"] for r in results.values()),
            "all_families_improve_p95":all(r["p95_improved"] for r in results.values()),
            "causal_attribution":"NOT_RUN","mixed_grid":"NOT_RUN","promotion":"BLOCKED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("summary",type=Path)
    a=p.parse_args()
    if a.summary.is_symlink() or not a.summary.is_file() or a.summary.stat().st_size>1048576:
        p.error("regular bounded JSON required")
    raw=a.summary.read_bytes()
    result=analyze(json.loads(raw,object_pairs_hook=unique))
    result["input_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
