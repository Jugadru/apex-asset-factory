import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.serialized_tangent_native import MATRIX,case_id
from asset_factory.native_atlas_qa import CASES

class SerializedMatrixTest(unittest.TestCase):
    def test_preserves_all_historical_cases(self):
        for family,cases in CASES.items():
            self.assertTrue(set(cases)<=set(MATRIX[family]))

    def test_preserves_prior_gt_texture_and_triangle_counts(self):
        self.assertTrue({(0,512,15080),(1,512,8168),(2,512,4904)}<=set(MATRIX["gt"]))

    def test_eight_distinct_cases(self):
        self.assertEqual(sum(map(len,MATRIX.values())),8)
        for cases in MATRIX.values():
            self.assertEqual(len(cases),len({case_id(l,s) for l,s,t in cases}))
