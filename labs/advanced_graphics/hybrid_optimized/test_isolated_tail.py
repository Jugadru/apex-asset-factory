import unittest,numpy as np
from isolated_tail import terminal,tile_bounds,pack,reduce_owned,GUARD
class Test(unittest.TestCase):
    def test_lattice(self):
        self.assertEqual(tile_bounds((7,9,17,19),3),(0,1,3,3))
        self.assertEqual([terminal((0,0,n,n)) for n in (1,8,9,17,33,1000)],[3,3,4,5,6,6])
    def test_pack(self):
        tiles=[dict(id=i,level=3,w=12,h=12) for i in range(20)]
        a,n=pack(tiles,32);self.assertEqual((a,n),pack(tiles[::-1],32))
        self.assertEqual(len(a),20)
        self.assertTrue(all(t["x"]%4==t["y"]%4==0 for t in a))
    def test_bad_tile(self):
        with self.assertRaises(ValueError):pack([dict(id=1,level=3,w=5,h=8)],32)
    def test_no_other_chart(self):
        x=np.array([0,1,7,8]);y=np.array([0,1,2,3])
        a=np.tile(np.array([255,0,0,255],np.uint8),(4,1))
        b=np.tile(np.array([0,255,0,255],np.uint8),(4,1))
        for s in (a,b):
            r,n=reduce_owned(x,y,{"albedo":s},(0,0,2,1),3,12,12)
            self.assertTrue(np.all(r["albedo"]==s[0]));self.assertEqual(n,2)
    def test_linear_albedo(self):
        a=np.array([[0,0,0,255],[255,255,255,255]],np.uint8)
        r,n=reduce_owned(np.array([0,1]),np.array([0,1]),{"albedo":a},(0,0,1,1),3,12,12)
        self.assertTrue(np.all(r["albedo"][...,:3]==188))
    def test_normal(self):
        a=np.array([[128,128,255,255],[180,128,243,255]],np.uint8)
        r,n=reduce_owned(np.array([0,1]),np.array([0,1]),{"normal":a},(0,0,1,1),3,12,12)
        v=r["normal"][4,4,:3]/127.5-1
        self.assertLess(abs(np.linalg.norm(v)-1),.01)
if __name__=="__main__":unittest.main(verbosity=2)
