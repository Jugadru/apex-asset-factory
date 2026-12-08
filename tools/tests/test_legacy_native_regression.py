"""Fail-closed checks for the independent historical comparison matrix."""
import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory import legacy_native_regression as legacy


class LegacyNativeRegressionTest(unittest.TestCase):
    def test_six_original_cases_and_historical_surface_lod_total(self):
        self.assertEqual({k: [(x[0],x[1]) for x in v] for k,v in legacy.CASES.items()},
                         {"2012":[(0,256),(1,256),(2,256)],"gt":[(0,256),(2,512)],"endurance":[(0,256)]})
        self.assertEqual(sum(c[2] for group in legacy.CASES.values() for c in group),520)
        self.assertEqual(len(legacy.EXPECTED_SWITCH),11)

    def test_strict_lod_failures_even_if_reference_has_same_values(self):
        self.assertEqual(legacy.lod_violations({"lod_levels":109,"base_uv0_degenerate":0,"lod_uv0_degenerate":0},109),[])
        self.assertEqual(len(legacy.lod_violations({"lod_levels":93,"base_uv0_degenerate":0,"lod_uv0_degenerate":168},109)),2)
        self.assertEqual(len(legacy.lod_violations({},109)),3)

    def test_native_count_requires_one_actual_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"audit.log"
            marker="APEX_TANGENT_GODOT PASS"
            path.write_text(marker+" 4954\n")
            self.assertEqual(legacy.count_marker(path,marker),4954)
            path.write_text(marker+" 4954\n"+marker+" 4954\n")
            with self.assertRaises(ValueError):
                legacy.count_marker(path,marker)

    def test_no_equivalence_without_png_identity(self):
        self.assertFalse(legacy.exact_png({"pixel_identity":"PASS","png_sha256_equal":False}))
        self.assertFalse(legacy.exact_png({"pixel_identity":"PASS"}))
        self.assertTrue(legacy.exact_png({"pixel_identity":"PASS","png_sha256_equal":True}))


if __name__=="__main__":
    unittest.main()
