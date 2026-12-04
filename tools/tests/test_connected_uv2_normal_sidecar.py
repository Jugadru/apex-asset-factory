import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_sidecar import assess,VIEWS,MODES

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
