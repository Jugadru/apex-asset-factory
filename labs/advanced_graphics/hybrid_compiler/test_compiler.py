import unittest,numpy as np
from hybrid_compile import chart_raster,layout,compile_group,reduce_tile
class Test(unittest.TestCase):
 def test_raster(self):
  row={'p':[0,0,0,1,0,0,1,1,0,0,1,0],'uv':[0,0,1,0,1,1,0,1],'ids':[0,1,2,0,2,3]};l,c,i,b=chart_raster([row],8);self.assertEqual(len(c),1);self.assertTrue(np.all(l==1));self.assertEqual((i,b),(0,0))
 def test_overlap(self):
  row={'p':[0,0,0,1,0,0,1,1,0],'uv':[0,0,1,0,1,1],'ids':[0,1,2]};_,_,i,b=chart_raster([row,row],8);self.assertGreater(i,0);self.assertGreater(b,0)
 def test_srgb(self):
  a=np.array([[[0,0,0,255],[255,255,255,255]],[[0,0,0,255],[255,255,255,255]]],np.uint8);self.assertEqual(reduce_tile(a,'albedo')[0,0,0],188);self.assertEqual(reduce_tile(a,'roughness')[0,0,0],128)
 def test_normal(self):
  a=np.tile(np.array([230,128,204,255],np.uint8),(4,4,1));q=reduce_tile(a,'normal');v=q[...,:3]/127.5-1;self.assertLess(abs(np.linalg.norm(v,axis=-1)-1).max(),.007)
 def test_isolation(self):
  l=np.zeros((16,16),np.int32);l[1:5,1:5]=1;l[6:11,6:11]=2;im=np.zeros((16,16,4),np.uint8);im[l==1]=[255,0,0,255];im[l==2]=[0,255,0,255];cs=[{'chart':1,'box':[1,1,5,5]},{'chart':2,'box':[6,6,11,11]}];tiles,groups=layout(cs,page=64);lev,n=compile_group((64,64),groups[(64,64)][0],l,{'albedo':im},2);self.assertEqual(n,41)
  for t in tiles:
   for mip,a in enumerate(lev['albedo']):
    x,y,w,h=[v>>mip for v in t['rect']];self.assertTrue(np.all(a[y:y+h,x:x+w]==([255,0,0,255] if t['chart']==1 else [0,255,0,255])))
 def test_layout_deterministic(self):
  cs=[{'chart':i,'box':[0,0,i+1,i+2]} for i in range(1,30)];self.assertEqual(layout(cs,page=64),layout(cs[::-1],page=64))
 def test_empty_donor(self):
  c=[{'chart':1,'box':[1,1,5,5]}];_,g=layout(c,page=64)
  with self.assertRaises(ValueError):compile_group((64,64),g[(64,64)][0],np.zeros((8,8),np.int32),{'albedo':np.zeros((8,8,4),np.uint8)},2)
if __name__=='__main__':unittest.main(verbosity=2)
