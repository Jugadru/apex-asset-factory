import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.material_factory import glb
from asset_factory.visual_isolation import variant, unpack


class VisualIsolationTest(unittest.TestCase):
    def fixture(self):
        return glb({"buffers":[{"byteLength":4}],"images":[{"bufferView":0}],
                    "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3},"indices":4}]}],
                    "materials":[{"normalTexture":{"index":0},"pbrMetallicRoughness":{"baseColorTexture":{"index":1}}}]},b"data")

    def test_uv2_only(self):
        raw=self.fixture()
        out,r=variant(raw,remove_uv2=True)
        a,bin_a=unpack(raw);b,bin_b=unpack(out)
        del a["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_1"]
        self.assertEqual(a,b);self.assertEqual(bin_a,bin_b)
        self.assertEqual(r["promotion"],"BLOCKED")

    def test_normal_only(self):
        raw=self.fixture()
        out,_=variant(raw,remove_normal=True)
        a,bin_a=unpack(raw);b,bin_b=unpack(out)
        del a["materials"][0]["normalTexture"]
        self.assertEqual(a,b);self.assertEqual(bin_a,bin_b)

    def test_combined_and_fail_closed(self):
        raw=self.fixture()
        out,_=variant(raw,remove_uv2=True,remove_normal=True)
        a,bin_a=unpack(raw);b,bin_b=unpack(out)
        del a["materials"][0]["normalTexture"]
        del a["meshes"][0]["primitives"][0]["attributes"]["TEXCOORD_1"]
        self.assertEqual(a,b);self.assertEqual(bin_a,bin_b)
        for options in ({},{"remove_uv2":True},{"remove_normal":True}):
            with self.assertRaises(ValueError):variant(out,**options)
