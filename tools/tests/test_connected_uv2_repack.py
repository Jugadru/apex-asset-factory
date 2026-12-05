import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_repack import repair_plan
from asset_factory.connected_uv2_audit import audit,labels_for

class ConnectedRepackTest(unittest.TestCase):
    def test_preserves_safe_chart_and_reparameterizes_small_one(self):
        parts=[{"positions":[(0,0,0),(1,0,0),(1,1,0),(0,1,0)],"indices":[0,1,2,0,2,3]},
               {"positions":[(0,0,1),(1,0,1),(0,1,1)],"indices":[0,1,2]}]
        plans=[[(.1,.1),(.2,.1),(.2,.2),(.1,.1),(.2,.2),(.1,.2)],[(.3,.3),(.31,.3),(.31,.30001)]]
        uv,r=repair_plan(parts,plans)
        self.assertEqual(r["split_charts"],1)
        self.assertEqual(r["singleton_reparameterized"],1)
        labels=labels_for(parts,uv)
        self.assertEqual(labels[0],labels[1])
        triangles=[coords[i:i+3] for coords in uv for i in range(0,len(coords),3)]
        self.assertEqual(audit(triangles,labels)["status"],"PASS")
        self.assertEqual((uv,r),repair_plan(parts,plans))
