import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_authored_profile_probe import profile_params,change_profile,import_text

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
