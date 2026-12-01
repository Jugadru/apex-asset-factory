import copy
import struct
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_uv0_crossover import crossover

class LegacyUV0CrossoverTests(unittest.TestCase):
    def setUp(self):
        self.doc={"meshes":[{"primitives":[{"attributes":{"POSITION":0,"TEXCOORD_0":1},"indices":2}]}],
            "accessors":[{"bufferView":0},{"bufferView":1,"componentType":5126,"type":"VEC2","count":2},{"bufferView":2}],
            "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":12},
                           {"buffer":0,"byteOffset":12,"byteLength":16},
                           {"buffer":0,"byteOffset":28,"byteLength":8}]}
        self.a=bytes(12)+struct.pack("<4f",.1,.2,.3,.4)+bytes(8)
        self.b=bytes(12)+struct.pack("<4f",.1,.2,.3,.5)+bytes(8)

    def test_only_uv_bytes_changed(self):
        result,receipt=crossover(self.doc,self.a,self.b)
        self.assertEqual(result,self.b)
        self.assertEqual(receipt["changed_uv_rows"],1)

    def test_non_uv_change_rejected(self):
        with self.assertRaises(ValueError):
            crossover(self.doc,self.a,b"X"+self.b[1:])

    def test_shared_and_overlapping_view_rejected(self):
        for mutation in ("alias","overlap"):
            d=copy.deepcopy(self.doc)
            if mutation=="alias":
                d["accessors"][0]["bufferView"]=1
            else:
                d["bufferViews"][2]["byteOffset"]=24
            with self.assertRaises(ValueError):
                crossover(d,self.a,self.b)
