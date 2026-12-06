import sys
import unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_current_quality import assess,GRID_POINTS

def fixture():
    png={"pixel_identity":"PASS","changed_pixels":0,"max_channel_delta":0}
    atlas={"status":"PASS","plan_aa":"PASS","overlap_pairs":0,"degenerate":0,"out_of_bounds":0,
           "below_1_25px":0,"chart_gap_violations":0,"min_altitude_px":1.3,
           "min_atlas_border_px":2.01,"min_chart_gap_lower_bound_px":4,
           "coverage_improved":True,"chart_count_reduced":True,"triangles":10}
    levels=[{"level":i,"status":"PASS","structural":deepcopy(atlas),
             "native_blender":{"status":"PASS"},"native_godot":{"status":"PASS"},
             "native_mesh":{"base_uv0_degenerate":0,"lod_uv0_degenerate":0,"triangles":10},
             "serialized_tangents":{"status":"STRUCTURAL_PASS"},
             "visual":{k:deepcopy(png) for k in ("atlas_aa","historical_aa","historical_atlas")}}
            for i in range(3)]
    pairs=[{"target_level":i,"target_triangles":10,"repeat":"PASS",
            "current_projection_grids":{k:{"status":"PASS","samples":n*10,"problems":1,
            "recovered":1,"unresolved":0} for k,n in GRID_POINTS.items()},
            "extra_holdout_regression":{"status":"FAIL"},"previous_vehicle_receipts":"FAIL"} for i in (1,2)]
    return levels,pairs

class CurrentQualityTests(unittest.TestCase):
    def test_archival_drift_not_blocking(self):
        a,b=fixture()
        a[0]["standalone_glb_sha256"]="new"
        result=assess("gt",a,b)
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["samples"],260)
        self.assertEqual(result["production_promotion"],"BLOCKED")
    def test_current_defects_block(self):
        for field,value in (("overlap_pairs",1),("degenerate",1),("min_altitude_px",1.24),
                            ("min_atlas_border_px",1.99),("min_chart_gap_lower_bound_px",3.99)):
            a,b=fixture();a[0]["structural"][field]=value
            self.assertEqual(assess("gt",a,b)["status"],"FAIL",field)
        a,b=fixture();b[0]["current_projection_grids"]["holdout"]["unresolved"]=1
        self.assertEqual(assess("gt",a,b)["status"],"FAIL")
        a,b=fixture();a[0]["native_godot"]["status"]="FAIL"
        self.assertEqual(assess("gt",a,b)["status"],"FAIL")
        a,b=fixture();a[0]["visual"]["atlas_aa"]["changed_pixels"]=1
        self.assertEqual(assess("gt",a,b)["status"],"FAIL")
        a,b=fixture();b[0]["current_projection_grids"].pop("extra")
        self.assertEqual(assess("gt",a,b)["status"],"FAIL")
        a,b=fixture()
        self.assertEqual(assess("2012",a,b)["status"],"FAIL")
