import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_fingerprint_chain import compatibility_profile
from asset_factory.legacy_authored_profile_probe import profile_params

class LegacyCompatibilityTest(unittest.TestCase):
    def test_only_automatic_lod_changes(self):
        text='[params]\nmeshes/generate_lods=true\nmeshes/force_disable_compression=true\nmeshes/ensure_tangents=true\ngltf/embedded_image_handling=1\ngltf/texture_map_mode=1\nimport_script/path=""\nother=42\n'
        result=compatibility_profile(text)
        self.assertEqual(profile_params(result),profile_params(text)|{"meshes/generate_lods":"false"})
        self.assertIn("other=42",result)
        for changed in ('meshes/ensure_tangents','gltf/embedded_image_handling'):
            lines=[x for x in text.splitlines() if not x.startswith(changed+"=")]
            with self.assertRaises(ValueError):
                compatibility_profile("\n".join(lines))
