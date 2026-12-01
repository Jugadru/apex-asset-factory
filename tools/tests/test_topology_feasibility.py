import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.topology_feasibility import metrics,assess_target
from asset_factory.legacy_architecture_probe import target_matrix

class TopologyFeasibilityTest(unittest.TestCase):
    def test_connected_star_bound(self):
        p=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(.5,.5,0)]
        f=[(0,1,4),(1,2,4),(2,3,4),(3,0,4)]
        m=metrics(p,f)
        self.assertEqual(m["free_rows"],1)
        self.assertEqual(m["interior_only_triangle_floor"],2)
        self.assertEqual(assess_target(m,2),"NOT_RULED_OUT")
        self.assertEqual(assess_target(m,1),"BELOW_PROTECTED_FLOOR")
        self.assertEqual(assess_target(m,3),"INTERIOR_PARITY")

    def test_fragmented_triangles_are_all_locked(self):
        p=[(0,0,0),(1,0,0),(0,1,0),(0,1,0),(1,0,0),(1,1,0)]
        m=metrics(p,[(0,1,2),(3,4,5)])
        self.assertEqual(m["components"],2)
        self.assertEqual(m["protected_rows"],6)
        self.assertEqual(m["interior_only_triangle_floor"],2)
        self.assertEqual(assess_target(m,1),"BELOW_PROTECTED_FLOOR")

    def test_nonmanifold_is_not_certified(self):
        p=[(0,0,0),(1,0,0),(0,1,0),(0,-1,0),(0,0,1)]
        m=metrics(p,[(0,1,2),(1,0,3),(0,1,4)])
        self.assertIsNone(m["interior_only_triangle_floor"])
        self.assertEqual(assess_target(m,1),"INVALID_TOPOLOGY")

    def test_every_stock_target_counted(self):
        p=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(.5,.5,0)]
        d=target_matrix([{"key":"0:0","positions":p,"indices":[0,1,4,1,2,4,2,3,4,3,0,4],
                          "targets":[{"target":2,"stock_bad":1},{"target":1,"stock_bad":0}]}])
        self.assertEqual(d["targets"],2)
        self.assertEqual(d["classifications"],{"NOT_RULED_OUT":1,"BELOW_PROTECTED_FLOOR":1})
