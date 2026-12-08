import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.production_review_capture import match_identity

class RecoveryIdentityTests(unittest.TestCase):
    def test_exact_identity(self):
        e={"level":0,"sha256":"a"*64,"bytes":123,"triangles":10,"components":4,
           "materials":["paint"],"material_route":"EMBEDDED_UV0","workspace_path":"level0/editor/asset.glb"}
        self.assertTrue(match_identity(e,dict(e)))
        for key,value in (("level",1),("sha256","b"*64),("bytes",124),("triangles",11),
            ("components",5),("materials",["rubber"]),("material_route","UV2"),("workspace_path","other.glb")):
            with self.subTest(key=key):
                self.assertFalse(match_identity(e,e|{key:value}))
