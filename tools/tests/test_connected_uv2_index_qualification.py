import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_index_qualification import edge_inventory,compare_edges

class EdgeQualification(unittest.TestCase):
    def test_conflict_removed(self):
        a,b,c,d=(0,0,0),(1,0,0),(0,1,0),(0,-1,0)
        old=edge_inventory([(a,b,c),(a,b,d)])
        new=edge_inventory([(a,b,c),(a,d,b)])
        r=compare_edges(old,new)
        self.assertEqual(r["resolved_conflicts"],1)
        self.assertEqual(r["new_conflicts"],0)
        self.assertEqual(compare_edges(new,old)["new_conflicts"],1)
    def test_incidence_rejected(self):
        a,b,c=(0,0,0),(1,0,0),(0,1,0)
        with self.assertRaises(ValueError):
            compare_edges(edge_inventory([(a,b,c)]),{})
