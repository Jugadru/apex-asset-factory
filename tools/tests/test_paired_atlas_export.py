import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.paired_atlas_export import export_paired, verify_export
from asset_factory.uv_atlas import generate_atlas
from asset_factory.validate_glb import inspect
from asset_factory.material_factory import sha, enrich, glb
from test_uv_repair import fixture


class PairedAtlasExportTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.src=self.root/"source.glb"
        self.src.write_bytes(fixture(False))
        self.sha=sha(self.src.read_bytes())

    def test_round_trip_preserves_original_corners_and_shared_indices(self):
        dst=self.root/"pair.glb"
        result=export_paired(self.src,dst,self.sha,100)
        self.assertEqual(result["status"],"STRUCTURAL_EXPORT_VERIFIED")
        self.assertEqual(result["serialized_vertex_rows"],4)
        self.assertEqual(result["paired"]["shared_index_edges"],1)
        self.assertEqual(result["uv2_overlap"],"PASS")
        self.assertEqual(result["native_godot"],"NOT_RUN")
        self.assertEqual(result["promotion"],"BLOCKED")
        _,doc,dec=inspect(dst,100,allow_uv2=True)
        p=doc["meshes"][0]["primitives"][0]
        ids=[r[0] for r in dec[p["indices"]]]
        self.assertEqual(ids,[0,1,2,1,3,2])
        self.assertEqual(self.src.read_bytes(),fixture(False))
        repeat=self.root/"repeat.glb"
        export_paired(self.src,repeat,self.sha,100)
        self.assertEqual(dst.read_bytes(),repeat.read_bytes())

    def test_maps_unchanged_against_independent_atlas(self):
        pair=self.root/"pair.glb";base=self.root/"base.glb"
        export_paired(self.src,pair,self.sha,100)
        generate_atlas(self.src,base,self.sha,100)
        _,a=enrich(base,100,256,True,uv_atlas=True)
        _,b=enrich(pair,100,256,True,uv_atlas=True)
        self.assertEqual(a["maps"],b["maps"])
        self.assertEqual(a["triangles"],b["triangles"])

    def test_reject_independent_layout_as_paired_export(self):
        base=self.root/"base.glb"
        generate_atlas(self.src,base,self.sha,100)
        with self.assertRaisesRegex(ValueError,"chart plan"):
            verify_export(self.src,base,self.sha,100)

    def test_hash_and_exclusive_output(self):
        dst=self.root/"pair.glb"
        with self.assertRaisesRegex(ValueError,"hash mismatch"):
            export_paired(self.src,dst,"0"*64,100)
        self.assertFalse(dst.exists())
        export_paired(self.src,dst,self.sha,100)
        with self.assertRaisesRegex(ValueError,"new regular"):
            export_paired(self.src,dst,self.sha,100)


if __name__=="__main__":
    unittest.main()
