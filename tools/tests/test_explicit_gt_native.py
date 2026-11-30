import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.explicit_gt_native import verify_import_policy, validate_native_receipt


class ExplicitGTTest(unittest.TestCase):
    def test_policy_requires_no_automatic_lods(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"asset.import"
            p.write_text("meshes/force_disable_compression=true\nmeshes/generate_lods=false\n")
            verify_import_policy(p)
            p.write_text("meshes/force_disable_compression=true\nmeshes/generate_lods=true\n")
            with self.assertRaises(ValueError):verify_import_policy(p)

    def test_receipt_rejects_auto_lod_and_wrong_count(self):
        r={"triangles":[15080,8000,4904],"automatic_lods":[0,0,0],"wheel_world_pivots":"PASS",
           "material_interfaces":"PASS","native_uv_tangents":"PASS","missing_lod3_rejected":True}
        validate_native_receipt(r,[15080,8000,4904])
        for patch in ({"automatic_lods":[0,1,0]},{"triangles":[15080,4904,4904]},{"missing_lod3_rejected":False},{"wheel_world_pivots":"FAIL"}):
            with self.assertRaises(ValueError):validate_native_receipt(dict(r,**patch),[15080,8000,4904])
