"""Orchestration tests only: mocked native tools must not be read as native evidence."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory import native_atlas_qa as qa


class NativeAtlasMatrixTest(unittest.TestCase):
    def run_matrix(self,family,unstable=False):
        reports=[]
        with tempfile.TemporaryDirectory() as temp:
            workspace=Path(temp)/"qa"
            current={}
            def build(request,blender,godot,src,derived_lod):
                current["lod"]=derived_lod
                return {"status":"BUILT"}
            def stage(src,sha,blender,godot,dst,size,capture,repair,normal,atlas=False,resolution=2048):
                self.assertTrue(capture and repair and normal)
                triangles=next(t for lod,_,t in qa.CASES[family] if lod==current["lod"])
                return {"status":"PASS","asset":{"triangles":triangles,"sha256":"fixture","maps":[]},
                        "blender_uv_precision":{"subpixel_altitude_triangles":0},
                        "godot_uv_precision":{"subpixel_altitude_triangles":0}}
            def audit(godot,staging):
                return {"lod_levels":qa.LOD_COUNTS[family][current["lod"]],
                        "base_uv0_degenerate":0,"lod_uv0_degenerate":0}
            def compare(a,b,w,h):
                bad=unstable and "repeat" in str(b)
                return {"pixel_identity":"FAIL" if bad else "PASS","png_sha256_equal":not bad}
            stream=io.StringIO()
            with patch.object(sys,"argv",["qa","--family",family,"--blender","fixture","--godot","fixture","--workspace",str(workspace)]), \
                 patch.object(qa,"build",side_effect=build),patch.object(qa,"digest",return_value="fixture"), \
                 patch.object(qa,"stage",side_effect=stage) as staged,patch.object(qa,"audit_lod_uv",side_effect=audit), \
                 patch.object(qa,"capture_full_detail",return_value={"sha256":"fixture"}) as captured, \
                 patch.object(qa,"compare_pngs",side_effect=compare),contextlib.redirect_stdout(stream):
                code=qa.main()
            for line in stream.getvalue().splitlines():
                if line.startswith("APEX_NATIVE_ATLAS_CASE "):
                    reports.append(json.loads(line.split(" ",1)[1]))
        return code,reports,staged.call_count,captured.call_count

    def test_all_six_source_cases_have_aa_and_ab(self):
        reports=[]
        for family in qa.CASES:
            code,rows,stages,captures=self.run_matrix(family)
            self.assertEqual(code,0)
            self.assertEqual(stages,2*len(rows))
            self.assertEqual(captures,3*len(rows))
            reports.extend(rows)
        self.assertEqual(len(reports),6)
        self.assertEqual(sum(r["lod_uv0"]["lod_levels"] for r in reports),520)
        for row in reports:
            self.assertEqual(row["full_detail_aa"]["pixel_identity"],"PASS")
            self.assertEqual(row["full_detail_pixel_identity"],"PASS")

    def test_unstable_reference_stops_before_candidate(self):
        code,rows,stages,captures=self.run_matrix("gt",unstable=True)
        self.assertEqual(code,1)
        self.assertEqual(stages,len(rows))
        self.assertEqual(captures,2*len(rows))
        for row in rows:
            self.assertIn("A/A unstable",row["error"])
            self.assertNotIn("atlas",row)


if __name__=="__main__":
    unittest.main()
