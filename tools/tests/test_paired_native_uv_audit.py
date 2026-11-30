"""Synthetic UV receipts, not native runtime evidence."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.paired_native_uv_audit import compare


def fixture():
    a=(0.,0.,.1,.1);b=(1.,0.,.4,.1);c=(0.,1.,.1,.4);d=(1.,1.,.4,.4)
    return [[a,b,c],[b,d,c]]


class PairedNativeAuditTest(unittest.TestCase):
    def test_reorder_flip_and_exact_shared_edge(self):
        e=fixture()
        a=[[(u,1-v,x,1-y) for u,v,x,y in reversed(t)] for t in reversed(e)]
        r=compare(e,[0,0],2,a,2048,True)
        self.assertEqual(r["uv2_overlap"],"PASS")
        self.assertEqual(r["paired_charts"],1)
        self.assertEqual(r["precision_gate"],"PASS")
        self.assertEqual(r["promotion"],"BLOCKED")

    def test_duplicate_and_missing_rejected(self):
        e=fixture()
        for a in ([e[0],e[0]],e[:1]):
            with self.assertRaises(ValueError):
                compare(e,[0,0],2,a,2048)

    def test_uv0_drift_rejected(self):
        e=fixture();a=[list(t) for t in e]
        u,v,x,y=a[1][1];a[1][1]=(u+.001,v,x,y)
        with self.assertRaisesRegex(ValueError,"corner drift"):
            compare(e,[0,0],2,a,2048)

    def test_shared_edge_split_even_below_tolerance_rejected(self):
        e=fixture();a=[list(t) for t in e]
        u,v,x,y=a[1][0];a[1][0]=(u,v,x-.000001,y)
        with self.assertRaisesRegex(ValueError,"shared edge split"):
            compare(e,[0,0],2,a,2048)

    def test_overlap_on_same_side_rejected(self):
        e=fixture()
        e[1][1]=(1.,1.,.2,.2)
        with self.assertRaisesRegex(ValueError,"overlap"):
            compare(e,[0,0],2,e,2048)

    def test_subpixel_does_not_pass_precision(self):
        e=[[(0.,0.,.1,.1),(1.,0.,.4,.1),(0.,1.,.2,.1001)]]
        r=compare(e,[0],1,e,2048)
        self.assertEqual(r["subpixel_altitude_triangles"],1)
        self.assertEqual(r["precision_gate"],"FAIL")


if __name__=="__main__":
    unittest.main()
