import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_persistence import fingerprint_gate

class PersistedAtlasFingerprintTest(unittest.TestCase):
    def test_exact_nonempty(self):
        data={"meshes":{"body":{"uv2":"abc","tangents":"def"}},"unique_textures":1}
        fingerprint_gate(data,data,"same","same")
    def test_drift_and_empty_fail(self):
        data={"meshes":{"body":{"uv2":"abc"}},"unique_textures":1}
        for a,b,x,y in ((data,data,"a","b"),(data,{"meshes":{"body":{"uv2":"xyz"}},"unique_textures":1},"a","a"),({},{},"a","a")):
            with self.assertRaises(ValueError):
                fingerprint_gate(a,b,x,y)
