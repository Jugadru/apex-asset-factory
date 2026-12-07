"""Compare Godot SurfaceTool frames against official Mikk on identical imported arrays."""
import ctypes as C
import json
import math

def audit(path,library):
    f=C.CDLL(str(library)).agl_mikk
    fp=C.POINTER(C.c_float);ip=C.POINTER(C.c_int32)
    f.argtypes=[C.c_int,C.c_int,fp,fp,fp,ip,fp];f.restype=C.c_int
    rows=json.loads(path.read_text())
    result=[]
    for row in rows:
        p,n,uv,ids,frames=(row[k] for k in ("p","n","uv","ids","frames"))
        count=len(p)//3
        if not(count and len(p)==len(n)==count*3 and len(uv)==count*2 and len(frames)==count*4 and len(ids)%3==0 and ids):
            raise ValueError("Godot frame audit extent")
        def floats(v):return (C.c_float*len(v))(*v)
        out=(C.c_float*(len(ids)*4))()
        if f(count,len(ids)//3,floats(p),floats(n),floats(uv),(C.c_int32*len(ids))(*ids),out)!=1:
            raise ValueError("Godot frame audit direct Mikk failed")
        max_angle=0.;same=opposite=0
        for i,v in enumerate(ids):
            a=out[i*4:i*4+3];b=frames[v*4:v*4+3]
            d=math.sqrt(sum(x*x for x in a)*sum(x*x for x in b))
            if not math.isfinite(d) or d<=0:raise ValueError("invalid comparison vector")
            max_angle=max(max_angle,math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(a,b))/d)))))
            same+=int(out[i*4+3]==frames[v*4+3])
            opposite+=int(out[i*4+3]==-frames[v*4+3])
        result.append({"component":row["component"],"surface":row["surface"],"corners":len(ids),"tangent_max_deg":max_angle,"same_sign":same,"opposite_sign":opposite})
    if not result:raise ValueError("empty Godot frame audit")
    return {"status":"MEASURED","scope":"identical imported Godot attributes; not GLB-to-render equivalence","surfaces":len(result),"corners":sum(x["corners"] for x in result),"tangent_max_deg":max(x["tangent_max_deg"] for x in result),"same_sign":sum(x["same_sign"] for x in result),"opposite_sign":sum(x["opposite_sign"] for x in result),"details":result}
