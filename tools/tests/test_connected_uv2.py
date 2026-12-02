import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_audit import audit,labels_for,compare_native

class ConnectedUV2Test(unittest.TestCase):
    def setUp(self):
        self.tris=[[(.1,.1),(.4,.1),(.4,.4)],[(.1,.1),(.4,.4),(.1,.4)],
                   [(.5,.5),(.8,.5),(.8,.8)]]
    def test_connected_and_separate_islands(self):
        m=audit(self.tris,[0,0,1])
        self.assertEqual(m["status"],"PASS")
        self.assertEqual(m["charts"],2)
        self.assertEqual(m["overlap_pairs"],0)
        self.assertAlmostEqual(m["occupied_uv_fraction"],.135)
    def test_overlap_is_detected_even_with_same_label(self):
        m=audit([self.tris[0],self.tris[0]],[0,0])
        self.assertEqual(m["status"],"FAIL")
        self.assertEqual(m["overlap_pairs"],1)
    def test_margin_between_charts(self):
        m=audit(self.tris[:2],[0,1])
        self.assertEqual(m["status"],"FAIL")
        self.assertGreater(m["chart_gap_violations"],0)
    def test_thin_triangle_rejected(self):
        m=audit([[(.1,.1),(.4,.1),(.2,.1001)]],[0])
        self.assertEqual(m["status"],"FAIL")
        self.assertEqual(m["below_1_25px"],1)
    def test_proxy_weld_does_not_modify_original_indices(self):
        part={"positions":[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(1,1,0),(0,0,0)],
              "indices":[0,1,2,5,4,3]}
        labels=labels_for([part],[[p for tri in self.tris[:2] for p in tri]])
        self.assertEqual(len(set(labels)),1)
        self.assertEqual(part["indices"],[0,1,2,5,4,3])
    def test_native_permutation_and_v_flip(self):
        expected=[[(.2,.3,*p) for p in tri] for tri in self.tris]
        actual=[[(u,1-v,s,1-t) for u,v,s,t in reversed(tri)] for tri in reversed(expected)]
        self.assertEqual(compare_native(expected,actual,[0,0,1],True)["status"],"PASS")
        actual[0][0]=(.9,.9,*actual[0][0][2:])
        with self.assertRaises(ValueError):compare_native(expected,actual,[0,0,1],True)
