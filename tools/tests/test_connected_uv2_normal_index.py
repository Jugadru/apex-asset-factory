import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_index import same_face

class IndexOwnerTest(unittest.TestCase):
    def test_permuted_and_small_float_error(self):
        a=[(1.,2.),(3.,4.),(5.,6.)]
        self.assertTrue(same_face(a,[(5.,6.),(1.0001,2.),(3.,4.)]))
    def test_reject_nearby_but_different_face(self):
        a=[(1.,2.),(3.,4.),(5.,6.)]
        self.assertFalse(same_face(a,[(5.,6.),(1.01,2.),(3.,4.)]))
