"""Standalone C ABI controls, no Blender or NumPy dependency."""
import ctypes as C
import sys
import unittest

LIB=C.CDLL(sys.argv.pop(1))
F=LIB.agl_mikk
F.argtypes=[C.c_int,C.c_int]+[C.POINTER(C.c_float)]*3+[C.POINTER(C.c_int32),C.POINTER(C.c_float)]
F.restype=C.c_int
def floats(a):return (C.c_float*len(a))(*a)
def call(p,n,u,ids):
    P,N,U=floats(p),floats(n),floats(u)
    before=bytes(P),bytes(N),bytes(U)
    I=(C.c_int32*len(ids))(*ids);O=floats([0]*len(ids)*4)
    status=F(len(p)//3,len(ids)//3,P,N,U,I,O)
    if before!=(bytes(P),bytes(N),bytes(U)):raise AssertionError("input mutation")
    return status,list(O)
P=[0,0,0,1,0,0,0,1,0]
N=[0,0,1]*3
class Controls(unittest.TestCase):
    def test_canonical(self):
        self.assertEqual(call(P,N,[0,0,1,0,0,1],[0,1,2]),(1,[1,0,0,1]*3))
    def test_mirrored(self):
        self.assertEqual(call(P,N,[0,0,-1,0,0,1],[0,1,2]),(1,[-1,0,0,-1]*3))
    def test_rotation(self):
        self.assertEqual(call(P,N,[0,0,0,1,-1,0],[0,1,2]),(1,[0,-1,0,1]*3))
    def test_corner_seams(self):
        s,o=call(P+P,N+N,[0,0,1,0,0,1,0,0,-1,0,0,1],[0,1,2,3,4,5])
        self.assertEqual((s,o),(1,[1,0,0,1]*3+[-1,0,0,-1]*3))
    def test_serialized_normal_preserved(self):
        import math
        z=.0096997479; x=math.sqrt(1-z*z)
        s,o=call(P,[x,0,z]*3,[0,0,1,0,0,1],[0,1,2])
        self.assertEqual(s,1)
        for i in range(0,len(o),4):
            self.assertAlmostEqual(x*o[i]+z*o[i+2],0,places=4)
    def test_invalid_index(self):
        self.assertEqual(call(P,N,[0,0,1,0,0,1],[0,1,9])[0],0)
    def test_repeat(self):
        a=call(P,N,[0,0,1,0,0,1],[0,1,2])
        self.assertEqual(a,call(P,N,[0,0,1,0,0,1],[0,1,2]))
if __name__=="__main__":unittest.main(verbosity=2)
