import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_bake import verify_pair,CHANNELS

class BakeReceiptTest(unittest.TestCase):
    def fixture(self):
        return {"status":"PASS","source_sha256":"a","triangles":3,"resolution":2048,
                "channels":{x:{"png_bytes":12,"png_sha256":"a"*64,"raw_sha256":"b"*64,
                 "missing_interior_pixels":0,"interior_pixels":5} for x in CHANNELS}}
    def test_complete(self):
        a=self.fixture()
        self.assertEqual(verify_pair(a,copy.deepcopy(a),"a",3),a)
    def test_reject_drift(self):
        a=self.fixture()
        b=copy.deepcopy(a)
        b["channels"]["albedo"]["raw_sha256"]="c"*64
        with self.assertRaises(ValueError):verify_pair(a,b,"a",3)
    def test_reject_incomplete_coverage(self):
        a=self.fixture()
        a["channels"]["coverage"]["missing_interior_pixels"]=1
        with self.assertRaises(ValueError):verify_pair(a,a,"a",3)
