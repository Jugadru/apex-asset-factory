import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.production_review_manifest import validate_levels,validate_material_uv0

def rows():
    return [{"level":i,"triangles":n,"status":"PASS","normal":{"status":"PASS"},
             "fidelity_gate":{"status":"PASS"},"channels":{"status":"PASS"}}
            for i,n in enumerate((100,80,60))]

class ProductionReviewTests(unittest.TestCase):
    def test_valid_ladder(self):
        validate_levels(rows())
    def test_reject_incomplete_and_overbudget(self):
        for data in (rows()[:2],rows()[::-1],rows()[:2]+[rows()[2]|{"triangles":76}]):
            with self.assertRaises(ValueError):validate_levels(data)
    def test_reject_unqualified(self):
        for key in ("normal","fidelity_gate","channels"):
            data=rows();data[1][key]={"status":"FAIL"}
            with self.assertRaises(ValueError):validate_levels(data)
    def test_material_route(self):
        validate_material_uv0({"materials":[{"normalTexture":{"index":0}}]})
        for tex in ({"index":0,"texCoord":1},{"index":0,"extensions":{"KHR_texture_transform":{"texCoord":1}}}):
            with self.assertRaises(ValueError):validate_material_uv0({"materials":[{"normalTexture":tex}]})
        with self.assertRaises(ValueError):validate_material_uv0({"materials":[{}]})
