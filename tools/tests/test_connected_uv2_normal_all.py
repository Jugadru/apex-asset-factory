import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_all import clean_receipts

class CleanRouteTests(unittest.TestCase):
    def fixture(self):
        return {"status":"PASS","repeat":"PASS","source_sha256":"a"*64,
            "normal":{"negative_z_pixels":0,"png_sha256":"b"*64,
                      "hemisphere_audit":{"status":"PASS","negative_z_pixels":0,"records":[],
                                          "examples_truncated":False,"unlocated":0,"ambiguous":0}},
            "coverage":{"missing_interior_pixels":0,"interior_pixels":100}}
    def test_clean(self):
        proof,proxy=clean_receipts(self.fixture(),"a"*64,"b"*64)
        self.assertEqual(proof["status"],"NOT_NEEDED")
        self.assertEqual(proxy["negative_after"],0)
        self.assertFalse(proxy["proxy_geometry_for_runtime"])
    def test_negative_never_skipped(self):
        for key in ("normal","audit"):
            b=self.fixture()
            target=b["normal"] if key=="normal" else b["normal"]["hemisphere_audit"]
            target["negative_z_pixels"]=1
            with self.assertRaises(ValueError):
                clean_receipts(b,"a"*64,"b"*64)
    def test_hash_and_missing_coverage(self):
        with self.assertRaises(ValueError):
            clean_receipts(self.fixture(),"a"*64,"c"*64)
        b=self.fixture()
        b["coverage"]["missing_interior_pixels"]=1
        with self.assertRaises(ValueError):
            clean_receipts(b,"a"*64,"b"*64)
