import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_procedural_chain import compare_chain

def report(lod,triangles):
    return {"lod":lod,"objects":[{"name":"Wheel","master":{"triangles":triangles,"components":1,
            "materials":[0],"uv0_zero":0},"object_contract":{"matrix_world":[[float(i==j) for j in range(4)] for i in range(4)],
            "world_bounds":[[0.,1.],[0.,1.],[0.,1.]],"material_slots":["rubber"]}}]}

class ProceduralMasterChainTest(unittest.TestCase):
    def test_chain_metrics(self):
        r=compare_chain([report(0,20),report(1,12),report(2,8)])
        self.assertTrue(r["strictly_decreasing_total"])
        self.assertEqual(r["levels"][2]["pivot_or_transform_drift"],[])
        self.assertEqual(r["levels"][2]["envelope_delta_m"],0)
        self.assertEqual(r["promotion"],"BLOCKED")

    def test_detects_drift(self):
        a,b,c=report(0,20),report(1,22),report(2,8)
        b["objects"][0]["object_contract"]["matrix_world"][0][3]=.1
        b["objects"][0]["object_contract"]["material_slots"]=["paint"]
        b["objects"][0]["object_contract"]["world_bounds"][0][1]=1.5
        c["objects"][0]["master"]["uv0_zero"]=1
        r=compare_chain([a,b,c])
        self.assertFalse(r["strictly_decreasing_total"])
        self.assertEqual(r["levels"][1]["pivot_or_transform_drift"],["Wheel"])
        self.assertEqual(r["levels"][1]["material_slots_drift"],["Wheel"])
        self.assertEqual(r["levels"][1]["object_triangle_increase"],["Wheel"])
        self.assertEqual(r["levels"][1]["envelope_delta_m"],.5)
        self.assertEqual(r["levels"][2]["uv0_zero"],1)

    def test_incomplete_or_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            compare_chain([report(0,20),report(2,8)])
        a=report(0,20)
        a["objects"].append(copy.deepcopy(a["objects"][0]))
        with self.assertRaises(ValueError):
            compare_chain([a,report(1,12),report(2,8)])
