import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_causal_probe import aggregate,FIELDS

class LegacyCausalTest(unittest.TestCase):
    def test_aggregate_counts_all_levels_and_preserves_examples(self):
        zero={k:0 for k in FIELDS}
        row={"node":"Wheel","surface":0,"base":dict(zero,triangles=9),
             "lods":[dict(zero,triangles=4,native_uv_degenerate=2,exact_uv_zero=1,examples=[{"area":0}]),
                     dict(zero,triangles=2,native_uv_degenerate=1,examples=[])]}
        result=aggregate([row])
        self.assertEqual(result["base"]["triangles"],9)
        self.assertEqual(result["generated"]["native_uv_degenerate"],3)
        self.assertEqual(result["generated"]["exact_uv_zero"],1)
        self.assertEqual(result["lod_levels"],2)
        self.assertEqual(result["top_offenders"][0]["examples"],[{"area":0}])

    def test_empty_receipt_rejected(self):
        with self.assertRaises(ValueError):
            aggregate([])
