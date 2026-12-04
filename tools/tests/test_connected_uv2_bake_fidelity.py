import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_bake_fidelity import foreground_metrics

class FidelityTest(unittest.TestCase):
    def test_excludes_background(self):
        a=bytes([0,0,0,255,10,20,30,255,100,100,100,255])
        b=bytes([255,255,255,255,10,30,50,255,100,100,100,255])
        mask=bytes([0,0,0,255,255,255,255,255,255,255,255,255])
        r=foreground_metrics(a,b,mask)
        self.assertEqual(r["pixels"],2)
        self.assertEqual(r["changed_pixels"],1)
        self.assertEqual(r["mae_rgb8"],5)
        self.assertEqual(r["p95_max_rgb8"],20)
        self.assertEqual(r["max_rgb8"],20)
    def test_rejects_empty_and_full_mask(self):
        for mask in (bytes([0,0,0,255]),bytes([255,255,255,255])):
            with self.assertRaises(ValueError):
                foreground_metrics(mask,mask,mask)
