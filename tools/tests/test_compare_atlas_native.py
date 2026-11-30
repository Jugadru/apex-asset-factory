"""Mock orchestration only; does not exercise Blender or Godot."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory import compare_atlas_native as qa


class CompareAtlasNativeTest(unittest.TestCase):
    def exercise(self,stable=True):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"case"
            args=SimpleNamespace(family="gt",blender="fixture",godot="fixture")
            def stage(src,sha,b,g,w,size,*flags,**kwargs):
                return {"status":"PASS","asset":{"triangles":4904,"sha256":"fixture","maps":[]}}
            with patch.object(qa,"build",return_value={"status":"BUILT"}), \
                 patch.object(qa,"stage",side_effect=stage), \
                 patch.object(qa,"digest",return_value="fixture"), \
                 patch.object(qa,"audit_lod_uv",return_value={"lod_levels":53}), \
                 patch.object(qa,"capture_full_detail",return_value={}), \
                 patch.object(qa,"exact_image",return_value=({},stable)), \
                 patch.object(qa,"candidate",side_effect=[{"status":"FAIL"},{"status":"PASS"},{"status":"PASS"}]) as cand:
                report=qa.run_case(args,root,2,512,4904)
            return report,cand.call_args_list

    def test_first_candidate_failure_does_not_skip_second(self):
        r,calls=self.exercise()
        self.assertEqual([c.args[-1] for c in calls],["independent","paired","adaptive"])
        self.assertEqual(r["candidates"]["paired"]["status"],"PASS")
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(r["promotion"],"BLOCKED")

    def test_unstable_reference_stops_both_candidates(self):
        r,calls=self.exercise(False)
        self.assertEqual(calls,[])
        self.assertIn("A/A unstable",r["error"])
        self.assertEqual(r["promotion"],"BLOCKED")


if __name__=="__main__":
    unittest.main()
