import unittest,numpy as np
from optimized import layout,certify,pack_orm,pack_rg8,rg8_error
class Test(unittest.TestCase):
 def test_alignment(self):
  cs=[{"chart":i,"box":[0,0,i+1,i+2]} for i in range(1,120)]
  for depth in (0,1,2,3):
   _,g=layout(cs,depth,512);self.assertTrue(certify(g,depth))
 def test_deterministic(self):
  cs=[{"chart":i,"box":[0,0,i+1,i+2]} for i in range(1,100)]
  self.assertEqual(layout(cs),layout(cs[::-1]))
 def test_overlap(self):
  t={"rect":[0,0,16,16]}
  with self.assertRaises(ValueError):certify({(64,64):[[t,t]]},2)
 def test_bad_alignment(self):
  with self.assertRaises(ValueError):certify({(64,64):[[{"rect":[4,0,16,16]}]]},2)
 def test_orm(self):
  a=np.full((4,4,4),17,np.uint8);b=np.full_like(a,54);c=np.full_like(a,123);q=pack_orm(a,b,c)
  self.assertTrue(np.all(q==[17,54,123,255]))
 def test_normals(self):
  a=np.tile(np.array([128,128,255,255],np.uint8),(8,8,1));q=pack_rg8(a);self.assertLess(rg8_error(a,q)[0],.01)
 def test_reject_negative(self):
  a=np.array([[[128,128,0,255]]],np.uint8)
  with self.assertRaises(ValueError):pack_rg8(a)
if __name__=="__main__":unittest.main(verbosity=2)
