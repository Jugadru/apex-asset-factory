"""Analytic fixture oracle, independent of Blender's projection implementation."""
import math

RES=512
SLOPES=(0.0,0.25,-0.25)
MAX_ANGLE_DEG=0.5  # fixed before experiment; RGB8 component rounding bound ~0.39 deg

def expected(slope):
    length=math.hypot(slope,1.)
    return (-slope/length,0.,1./length)

def angular_error(rgb,slope):
    v=tuple(2*float(x)-1 for x in rgb)
    length=math.sqrt(sum(x*x for x in v))
    if not math.isfinite(length) or length<=0:
        raise ValueError("invalid decoded normal")
    dot=sum(a*b/length for a,b in zip(v,expected(slope)))
    return math.degrees(math.acos(max(-1.,min(1.,dot))))
