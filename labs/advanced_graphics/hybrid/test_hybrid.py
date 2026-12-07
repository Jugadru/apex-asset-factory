import unittest, random
from hybrid_plan import pack,bytes_mips
class Test(unittest.TestCase):
 def test_bytes(self):self.assertEqual(bytes_mips(4,4,0,True),80);self.assertEqual(bytes_mips(4,4,0,False),320)
 def test_full_chain(self):self.assertEqual(bytes_mips(4,4,9,False),420)
 def test_isolation(self):
  p=pack([(0,0,400,400),(0,1,8,8)],2,True,512);self.assertEqual(p['isolated'],1);self.assertEqual(p['pages'],1)
 def test_guard(self):
  for d in range(4):
   for bc in (False,True):self.assertEqual(pack([(0,0,5,7)],d,bc,512)['guard'],(4 if bc else 1)*2**d)
 def test_invalid(self):
  with self.assertRaises(ValueError):pack([],7)
 def test_random_certificates(self):
  rng=random.Random(37)
  for _ in range(128):
   b=[(0,i,rng.randrange(1,500),rng.randrange(1,500)) for i in range(40)];p=pack(b,2,True,512);self.assertEqual(p['charts'],40);self.assertEqual(p,pack(b[::-1],2,True,512))
 def test_sampling_guard(self):
  # Analytic clamp-bilinear support at extreme chart edges, at all permitted levels.
  import math
  for d in range(4):
   for bc in (False,True):
    align=(4 if bc else 1)*2**d;guard=align
    for extent in range(1,257):
     size=math.ceil((extent+2*guard)/align)*align
     for l in range(d+1):
      for x in (guard,guard+extent):
       i=math.floor(x/(2**l)-.5)
       self.assertGreaterEqual(i,0);self.assertLess(i+1,size//2**l)
       if bc:self.assertEqual(size//2**l%4,0)
if __name__=='__main__':unittest.main(verbosity=2)
