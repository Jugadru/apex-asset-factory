import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_diagnose import barycentric,interior_weights

class OwnershipTest(unittest.TestCase):
    def test_both_windings(self):
        tri=[(0,0),(8,0),(0,8)]
        self.assertEqual(interior_weights((2,2),tri),(.5,.25,.25))
        self.assertEqual(interior_weights((2,2),tri[::-1]),(.25,.25,.5))
    def test_boundary_and_outside(self):
        tri=[(0,0),(8,0),(0,8)]
        for p in ((.1,2),(2,6),(9,9)):
            self.assertIsNone(interior_weights(p,tri))
        self.assertIsNone(barycentric((1,1),(0,0),(1,1),(2,2)))
