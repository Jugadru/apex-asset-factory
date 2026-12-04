import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_proxy_math import transfer,angle,decode

class NormalOracleTest(unittest.TestCase):
    def test_rotated_frame(self):
        o={"barycentric":[.2,.3,.5],"corner_normals":[[0,0,1]]*3,
           "uv0_frame":{"corner_tangents":[[1,0,0]]*3,"corner_signs":[1]*3},
           "uv2_frame":{"corner_tangents":[[0,1,0]]*3,"corner_signs":[1]*3}}
        v=transfer(o,[.75,.5,1.])
        self.assertAlmostEqual(v[0],0)
        self.assertLess(v[1],0)
        self.assertGreater(v[2],0)
        self.assertAlmostEqual(angle(v,v),0,places=5)
    def test_flat_and_inverted(self):
        self.assertAlmostEqual(angle(decode([.5,.5,0]),decode([.5,.5,1])),180)
