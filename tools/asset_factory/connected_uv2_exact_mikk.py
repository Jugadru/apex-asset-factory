"""Direct reference MikkTSpace adapter; no normal reconstruction or GLB mutation."""
import ctypes as C
import hashlib
from pathlib import Path
import shutil
from functools import lru_cache

from asset_factory.secure_run import run

LAB=Path(__file__).resolve().parents[2]/"labs"/"advanced_graphics"
BLOBS={"mikktspace.c":"0342ae0146f1e14854ad8d3309bbbc3d27adc9bc",
       "mikktspace.h":"52c44a713c60ebff71133a41e0711bbf7199fc5e"}

def build_library(work):
    work=Path(work).resolve()
    vendor=LAB/"vendor"/"mikktspace"
    for name,sha in BLOBS.items():
        data=(vendor/name).read_bytes()
        if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=sha:
            raise ValueError("Mikk upstream blob mismatch: "+name)
    cc=shutil.which("gcc")
    if not cc:raise ValueError("GCC required for AGL exact Mikk")
    lib=work/"agl_exact_mikk.so"
    if lib.exists():raise ValueError("fresh native library required")
    run([cc,"-std=c99","-O2","-fPIC","-shared","-ffp-contract=off","-fno-fast-math",
         str(LAB/"exact_mikk.c"),str(vendor/"mikktspace.c"),"-lm","-o",str(lib)],
        work,work/"mikk-build.log",60)
    return lib

@lru_cache(maxsize=1)
def _native(path):
    lib=C.CDLL(str(path))
    f=lib.agl_mikk
    f.argtypes=[C.c_int,C.c_int]+[C.POINTER(C.c_float)]*3+[C.POINTER(C.c_int32),C.POINTER(C.c_float)]
    f.restype=C.c_int
    return f

def frames(part,library):
    import numpy as np
    def req(ok,msg):
        if not ok:raise ValueError(msg)
    p=np.ascontiguousarray(part["positions"],dtype=np.float32)
    authored=np.asarray(part["normals"],dtype=np.float64)
    n=np.ascontiguousarray(authored,dtype=np.float32)
    uv=np.ascontiguousarray(part["uv2"],dtype=np.float32)
    raw=np.asarray(part["faces"])
    req(p.ndim==2 and p.shape[1]==3 and n.shape==p.shape and uv.shape==(len(p),2)
        and raw.ndim==2 and raw.shape[1]==3 and 0<len(raw)<=1000000
        and 0<len(p)<2**31,"invalid Mikk input extent")
    req(raw.dtype.kind in "iu" and np.all(raw>=0) and np.all(raw<len(p)),"invalid triangle index")
    ids=np.ascontiguousarray(raw,dtype=np.int32)
    req(np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(uv).all(),"nonfinite Mikk input")
    req(np.array_equal(n.astype(np.float64),authored),"authored normal is not serialized float32")
    req(np.max(np.abs(np.linalg.norm(authored,axis=1)-1))<.002,"invalid authored normal length")
    snapshot=n.tobytes()
    out=np.empty((len(ids),3,4),dtype=np.float32)
    fp=C.POINTER(C.c_float);ip=C.POINTER(C.c_int32)
    req(_native(str(Path(library).resolve()))(len(p),len(ids),p.ctypes.data_as(fp),n.ctypes.data_as(fp),
        uv.ctypes.data_as(fp),ids.ctypes.data_as(ip),out.ctypes.data_as(fp))==1,"reference Mikk failed")
    req(n.tobytes()==snapshot,"authored normal mutation")
    N=authored[ids];T=out[...,:3].astype(np.float64);sign=out[...,3].astype(np.float64)
    req(np.array_equal(N,n[ids].astype(np.float64)),"authored normal drift")
    req(np.isfinite(T).all() and np.max(abs(np.linalg.norm(T,axis=-1)-1))<.002 and
        np.max(abs(np.sum(N*T,axis=-1)))<.002 and np.all(abs(sign)==1),"invalid Mikk frames")
    return np.stack((T,np.cross(N,T)*sign[...,None],N),axis=-1)
