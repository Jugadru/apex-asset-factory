"""Independent source-frame normal direction oracle for a bake-only proxy."""
import math

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def unit(a):
    length=math.sqrt(dot(a,a))
    if not length or not math.isfinite(length):
        raise ValueError("invalid normal vector")
    return tuple(x/length for x in a)

def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

def blend(values,w):
    return tuple(sum(v[k]*t for v,t in zip(values,w)) for k in range(len(values[0])))

def basis(owner,key):
    w=owner["barycentric"]
    n=unit(blend(owner["corner_normals"],w))
    frame=owner[key]
    raw=blend(frame["corner_tangents"],w)
    t=unit(tuple(x-dot(raw,n)*y for x,y in zip(raw,n)))
    signs=frame["corner_signs"]
    if len(set(signs))!=1 or signs[0] not in (-1,1):
        raise ValueError("mixed tangent signs")
    b=tuple(signs[0]*x for x in cross(n,t))
    return (t,b,n)

def decode(rgb):
    return unit(tuple(2*x-1 for x in rgb[:3]))

def transfer(owner,rgb):
    src=basis(owner,"uv0_frame")
    dst=basis(owner,"uv2_frame")
    local=decode(rgb)
    world=tuple(sum(local[i]*src[i][k] for i in range(3)) for k in range(3))
    return unit(tuple(dot(world,v) for v in dst))

def angle(a,b):
    return math.degrees(math.acos(max(-1.,min(1.,dot(unit(a),unit(b))))))

def sample_repeat(pixels,uv):
    # NumPy image indexed bottom-left; bilinear repeat at texel centers.
    h,w,_=pixels.shape
    x,y=uv[0]*w-.5,uv[1]*h-.5
    i,j=math.floor(x),math.floor(y)
    fx,fy=x-i,y-j
    return tuple(float(v) for v in (
        pixels[j%h,i%w,:3]*(1-fx)*(1-fy)+
        pixels[j%h,(i+1)%w,:3]*fx*(1-fy)+
        pixels[(j+1)%h,i%w,:3]*(1-fx)*fy+
        pixels[(j+1)%h,(i+1)%w,:3]*fx*fy))
