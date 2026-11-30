import sys
from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory import explicit_lod as lod


class ExplicitLODTest(unittest.TestCase):
    def test_hysteresis_and_large_jumps(self):
        current=0
        for distance,expected in ((0,0),(27,0),(28,1),(24,1),(22,0),(73,2),(143,3),(138,3),(137,2),(0,0)):
            current=lod.select_level(distance,current)
            self.assertEqual(current,expected)

    def test_invalid_inputs(self):
        for distance,current in ((-1,0),(float("nan"),0),(float("inf"),0),(0,4),(0,True)):
            with self.assertRaises(ValueError):lod.select_level(distance,current)
        for thresholds in ((25,26,140),(25,70),(0,70,140)):
            with self.assertRaises(ValueError):lod.validate_policy(thresholds,3)

    def fixture(self, mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"vehicle.json"
            data={"schema":1,"vehicle_id":"gt-test","license":"ORIGINAL","thresholds_m":[25,70,140],"hysteresis_m":3,
                  "levels":[{"level":i,"file":f"lod{i}.glb","sha256":str(i)*64,"triangle_budget":200} for i in range(4)]}
            if mutate:mutate(data)
            p.write_text(json.dumps(data))
            nodes=[{"name":"Wheel_"+s+"_"+a} for s in ("L","R") for a in ("F","R")]
            reports=[({"sha256":str(i)*64,"triangles":100-i*20,"bytes":123,"wheel_nodes":[n["name"] for n in nodes]}, {"nodes":nodes}, []) for i in range(4)]
            with patch.object(lod,"inspect",side_effect=reports):
                return lod.verify_manifest(p)

    def test_manifest_order_and_promotion(self):
        r=self.fixture()
        self.assertEqual([x["triangles"] for x in r["levels"]],[100,80,60,40])
        self.assertEqual(r["promotion"],"BLOCKED")

    def test_reject_incomplete_or_wrong_hash(self):
        for mutation in (lambda d:d["levels"].pop(),lambda d:d["levels"][2].update(sha256="f"*64),lambda d:d["levels"][1].update(file="../lod1.glb")):
            with self.assertRaises(ValueError):self.fixture(mutation)


if __name__=="__main__":
    unittest.main()
