import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_sidecar import assess,VIEWS,MODES,calibration_details

class RuntimeNormalMetricsTest(unittest.TestCase):
    def fixture(self):
        mask=bytes([0,0,0,255,255,255,255,255])
        color=bytes([0,0,0,255,120,120,120,255])
        ref={f"v{v}-{m}":(mask if m=="mask" else color,"digest") for v in VIEWS for m in MODES}
        return {r:copy.deepcopy(ref) for r in ("reference","calibration","baseline","proxy")}
    def test_identity(self):
        result=assess(self.fixture())
        self.assertEqual(len(result),12)
        self.assertTrue(all(x["proxy"]["max_rgb8"]==0 for x in result.values()))
    def test_reject_control_drift(self):
        for mode in ("flat","mask"):
            r=self.fixture()
            r["proxy"]["v0-"+mode]=(b"bad","bad")
            with self.assertRaises(ValueError):assess(r)

    def test_calibration_difference_localized(self):
        mask=bytes([0,0,0,255,255,255,255,255])
        ref=bytes([0,0,0,255,120,120,120,255])
        actual=bytes([1,0,0,255,121,120,120,255])
        row=calibration_details(ref,actual,mask,2)
        self.assertEqual(row["changed_pixels"],1)
        self.assertEqual(row["max_rgb8"],1)
        self.assertEqual(row["histogram"],{1:1})
        self.assertEqual(row["changed_outside_foreground"],1)
        self.assertEqual(row["examples_top_left"][0]["xy"],[1,0])
