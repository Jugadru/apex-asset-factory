import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.seam_diagnostic import neutralize_uv2, digest
from asset_factory.paired_atlas_export import export_paired
from asset_factory.validate_glb import inspect
from test_uv_repair import fixture


class SeamControlTest(unittest.TestCase):
    def test_neutral_control_keeps_indexed_geometry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"source.glb";src.write_bytes(fixture(False))
            atlas=root/"atlas.glb"
            export_paired(src,atlas,digest(src),100,adaptive=True)
            before=digest(atlas)
            out=root/"control.glb"
            result=neutralize_uv2(atlas,out,before,100)
            self.assertEqual(result["promotion"],"BLOCKED")
            self.assertEqual(result["scope"],"INTENTIONALLY_INVALID_UV2_DIAGNOSTIC")
            self.assertEqual(digest(atlas),before)
            _,doc,rows=inspect(out,100,allow_uv2=True)
            prim=doc["meshes"][0]["primitives"][0]
            self.assertEqual(rows[prim["indices"]],[(0,),(1,),(2,),(1,),(3,),(2,)])
            self.assertTrue(all(tuple(v)==(0.,0.) for v in rows[prim["attributes"]["TEXCOORD_1"]]))
            with self.assertRaisesRegex(ValueError,"new control"):
                neutralize_uv2(atlas,out,before,100)

    def test_wrong_source_hash_fails_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"source.glb";src.write_bytes(fixture(False))
            atlas=root/"atlas.glb";export_paired(src,atlas,digest(src),100)
            out=root/"control.glb"
            with self.assertRaisesRegex(ValueError,"identity"):
                neutralize_uv2(atlas,out,"0"*64,100)
            self.assertFalse(out.exists())


if __name__=="__main__":
    unittest.main()
