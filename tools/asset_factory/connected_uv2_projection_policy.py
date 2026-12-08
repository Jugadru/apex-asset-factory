"""Independent, deterministic projection-candidate policy; no external dependency."""
import math

RANGES=(.005,.02,.05,.1)
CONE_DEGREES=(15,30,45)
MIN_AUTHORED_DOT=.5  # experimental screening, not texture-fidelity acceptance
AMBIGUITY_DISTANCE=.001
AMBIGUITY_NORMAL_DOT=math.cos(math.radians(15))

def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def sub(a,b):return tuple(x-y for x,y in zip(a,b,strict=True))
def length(v):return math.sqrt(dot(v,v))
def unit(v):
    d=length(v)
    if not math.isfinite(d) or d<=1e-12:raise ValueError("invalid direction")
    return tuple(x/d for x in v)

def barycentric(point,a,b,c):
    u,v,w=sub(b,a),sub(c,a),sub(point,a)
    uu,uv,vv,wu,wv=dot(u,u),dot(u,v),dot(v,v),dot(w,u),dot(w,v)
    den=uu*vv-uv*uv
    if not math.isfinite(den) or den<=0:raise ValueError("degenerate source triangle")
    y=(wu*vv-wv*uv)/den
    z=(wv*uu-wu*uv)/den
    weights=(1-y-z,y,z)
    if any(not math.isfinite(x) or x<-.0001 or x>1.0001 for x in weights):
        raise ValueError("hit outside source triangle")
    # Do not clamp or silently substitute a different point.
    return weights

def select(candidates,limit):
    valid=[c for c in candidates if c["distance_fraction"]<=limit and c["authored_dot"]>=MIN_AUTHORED_DOT]
    if not valid:return {"status":"NO_CANDIDATE","candidate":None}
    valid.sort(key=lambda c:(c["distance_fraction"],-c["authored_dot"],c["face"],c["direction"]))
    best=valid[0]
    for other in valid[1:]:
        if other["distance_fraction"]-best["distance_fraction"]>AMBIGUITY_DISTANCE:break
        if length(sub(other["point_fraction"],best["point_fraction"]))>AMBIGUITY_DISTANCE or dot(other["source_normal"],best["source_normal"])<AMBIGUITY_NORMAL_DOT:
            return {"status":"AMBIGUOUS","candidate":best}
    return {"status":"CANDIDATE","candidate":best}

def classify(miss,nearest_fraction):
    if not miss:return "OPPOSITE_GEOMETRIC_NORMAL"
    if nearest_fraction is None:return "NO_NEAREST"
    return "OUTSIDE_RANGE" if nearest_fraction>RANGES[-1] else "DIRECTION_OR_BOUNDARY"
