import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_parts import pair

class ProjectionPairTests(unittest.TestCase):
    def inventory(self):
        return {"roots":["wheel","body"],"transforms":{"wheel":{"translation":[0,0,0]},"body":{}},
            "parts":{("wheel","rubber"):{},("body","paint"):{}}}
    def test_order_independent(self):
        a=self.inventory();b=copy.deepcopy(a)
        b["parts"]=dict(reversed(list(b["parts"].items())))
        self.assertEqual(pair(a,b),[("body","paint"),("wheel","rubber")])
    def test_missing_or_wrong_material(self):
        a=self.inventory();b=copy.deepcopy(a)
        b["parts"].pop(("wheel","rubber"))
        with self.assertRaises(ValueError):pair(a,b)
        b["parts"][("wheel","paint")]={}
        with self.assertRaises(ValueError):pair(a,b)
    def test_transform_drift(self):
        a=self.inventory();b=copy.deepcopy(a)
        b["transforms"]["wheel"]["translation"][0]=.001
        with self.assertRaises(ValueError):pair(a,b)
