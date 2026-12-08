import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_current_baking import fidelity_gate

def fixture():
    return {"status":"MEASURED","aa":"PASS","metrics":{
        f"v{v}-{c}":{"pixels":100,"mae_rgb8":1.0,"p95_max_rgb8":4}
        for v in range(2) for c in ("albedo","roughness","metallic")}}

class CurrentBakeTests(unittest.TestCase):
    def test_runtime_channel_gate(self):
        self.assertEqual(fidelity_gate(fixture())["status"],"PASS")
        for field,value in (("mae_rgb8",3.01),("p95_max_rgb8",13),("pixels",0),("mae_rgb8",float("nan"))):
            r=fixture();r["metrics"]["v1-albedo"][field]=value
            self.assertEqual(fidelity_gate(r)["status"],"FAIL")
        r=fixture();r["metrics"].pop("v0-metallic")
        self.assertEqual(fidelity_gate(r)["status"],"FAIL")
        r=fixture();r["aa"]="FAIL"
        self.assertEqual(fidelity_gate(r)["status"],"FAIL")
