import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_compat_chain import (HISTORICAL_PARAMS,compatibility_profile,
    verify_compatibility_profile,visual_gate,fixture)
from asset_factory.legacy_authored_profile_probe import profile_params

class LegacyCompatibilityTest(unittest.TestCase):
    def historical(self):
        return "[remap]\npath=\"old\"\n[params]\n"+"".join(k+"="+v+"\n" for k,v in HISTORICAL_PARAMS.items())+"other=42\n"

    def test_only_automatic_lod_changes(self):
        result=compatibility_profile(self.historical())
        self.assertEqual(profile_params(result),HISTORICAL_PARAMS|{"meshes/generate_lods":"false"})
        self.assertIn("other=42",result)
        self.assertNotIn('path="old"',result)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"asset.glb.import"
            p.write_text(result)
            verify_compatibility_profile(p)

    def test_wrong_profile_rejected(self):
        with self.assertRaises(ValueError):
            compatibility_profile(self.historical().replace("gltf/embedded_image_handling=1","gltf/embedded_image_handling=3"))

    def test_all_six_exact_comparisons_required(self):
        good={"pixel_identity":"PASS","png_sha256_equal":True,"changed_pixels":0}
        rows={k:good.copy() for k in ("historical_aa","editor_aa","bundled_aa","historical_editor","historical_bundled","editor_bundled")}
        self.assertTrue(visual_gate(rows))
        rows["historical_bundled"]["changed_pixels"]=1
        self.assertFalse(visual_gate(rows))
        del rows["historical_bundled"]
        with self.assertRaises(ValueError):
            visual_gate(rows)

    def test_bundled_fixture_is_only_path_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            w=Path(tmp)
            for name in ("pbr_godot.gd","lod_uv_audit.gd","legacy_authored_capture.gd"):
                fixture(w,name,True)
                text=(w/name).read_text()
                self.assertIn('load("res://asset.scn")',text)
                self.assertNotIn('load("res://asset.glb")',text)
