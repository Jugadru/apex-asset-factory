import unittest
import numpy as np
from island_layers import plan,extend_layer,mip_chain
class Tests(unittest.TestCase):
    def setUp(self):
        self.l=np.zeros((16,32),np.int32);self.l[2:9,2:8]=1;self.l[5:12,11:23]=2;self.l[4,4]=2
        self.i=np.zeros((*self.l.shape,4));self.i[self.l==1]=[1,0,0,1];self.i[self.l==2]=[0,1,0,1]
    def test_source_and_isolation(self):
        original=self.i.copy()
        for r in plan(self.l)['charts']:
            a=extend_layer(self.i,self.l,r);expected=[1,0,0,1] if r['chart']==1 else [0,1,0,1]
            for m in mip_chain(a):self.assertTrue(np.all(m==expected))
        np.testing.assert_array_equal(original,self.i)
    def test_uv_center_preservation(self):
        for r in plan(self.l)['charts']:
            y,x=np.nonzero(self.l==r['chart']);u=np.stack(((x+.5)/32,(y+.5)/16),axis=1)
            actual=u*r['uv_scale']+r['uv_bias'];expected=np.stack((x-r['box'][0]+r['guard']+.5,y-r['box'][1]+r['guard']+.5),axis=1)/r['size']
            np.testing.assert_allclose(actual,expected,atol=1e-15)
    def test_padding_adapts(self):
        self.assertEqual([plan(self.l,k)['guard'] for k in range(5)],[2,2,4,8,16])
    def test_budget(self):
        with self.assertRaises(ValueError):plan(self.l,budget_bytes=1)
    def test_extent(self):
        with self.assertRaises(ValueError):plan(self.l,max_side=8)
    def test_normals(self):
        a=np.zeros((8,4,4));a[:,:,:]=[.8,.5,.9,1];a[:,::2,:]=[.2,.5,.9,1]
        for m in mip_chain(a,True)[1:]:np.testing.assert_allclose(np.linalg.norm(m[...,:3]*2-1,axis=-1),1,atol=1e-14)
    def test_cancellation(self):
        with self.assertRaises(ValueError):mip_chain(np.array([[[1,.5,.5,1],[0,.5,.5,1]]]),True)
    def test_determinism(self):
        for r in plan(self.l)['charts']:np.testing.assert_array_equal(extend_layer(self.i,self.l,r),extend_layer(self.i,self.l,r))
    def test_bucket_and_cost(self):
        p=plan(self.l);total=sum(sum(m.size for m in mip_chain(extend_layer(self.i,self.l,r))) for r in p['charts'])*5
        self.assertEqual(p['rgba8_mip_bytes'],total)
    def test_invalid(self):
        with self.assertRaises(ValueError):plan(np.array([[0,-1]]))
if __name__=='__main__':unittest.main(verbosity=2)
