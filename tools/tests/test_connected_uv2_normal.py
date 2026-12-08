import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal import verify_normal_pair,FILES

class NormalReceiptTest(unittest.TestCase):
    def fixture(self):
        a={"status":"PASS","source_sha256":"a","triangles":3,"resolution":2048,"source_uv":"UV0","target_uv":"UV2"}
        for k in FILES:
            a[k]={"interior_pixels":5,"missing_interior_pixels":0,"png_bytes":12,"png_sha256":"a"*64,"raw_sha256":"b"*64,"interior_sha256":k}
        return a
    def test_complete(self):
        a=self.fixture()
        self.assertEqual(verify_normal_pair(a,copy.deepcopy(a),"a",3),a)
    def test_reject_flat_or_drift(self):
        a=self.fixture()
        b=copy.deepcopy(a);b["normal"]["interior_sha256"]="flat"
        with self.assertRaises(ValueError):verify_normal_pair(b,b,"a",3)
        with self.assertRaises(ValueError):verify_normal_pair(a,b,"a",3)
    def test_reject_missing_coverage(self):
        a=self.fixture();a["coverage"]["missing_interior_pixels"]=1
        with self.assertRaises(ValueError):verify_normal_pair(a,a,"a",3)
