import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_authored_profile_probe import profile_params,change_profile,import_text,exact

class AuthoredProfileProbeTest(unittest.TestCase):
    def test_only_requested_keys_change(self):
        text='[remap]\npath="old"\n[deps]\nsource_file="res://asset.glb"\n[params]\nmeshes/generate_lods=true\ngltf/embedded_image_handling=1\nother=42\n'
        p=change_profile(import_text(text),{"meshes/generate_lods":"false"})
        self.assertEqual(profile_params(p),{"meshes/generate_lods":"false","gltf/embedded_image_handling":"1"})
        self.assertIn("other=42",p)
        self.assertNotIn('path="old"',p)
    def test_duplicate_and_unknown_reject(self):
        with self.assertRaises(ValueError):
            profile_params("[params]\nmeshes/generate_lods=true\nmeshes/generate_lods=false\n")
        with self.assertRaises(ValueError):
            change_profile("[params]\n",{"unknown":"true"})

    def test_exact_receipt_takes_one_argument_and_rejects_partial_identity(self):
        good={"pixel_identity":"PASS","png_sha256_equal":True,"changed_pixels":0}
        self.assertTrue(exact(good))
        for delta in ({"pixel_identity":"FAIL"},{"png_sha256_equal":False},{"changed_pixels":1}):
            self.assertFalse(exact(good|delta))
        self.assertFalse(exact({"pixel_identity":"PASS"}))
