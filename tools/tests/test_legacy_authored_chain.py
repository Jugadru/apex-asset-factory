import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.legacy_authored_chain import verify_chain,verify_receipt,verify_profile,PROFILE

class LegacyAuthoredChainTest(unittest.TestCase):
    def test_chain_keeps_historical_reductions_and_maps(self):
        verify_chain([100,90,75],["a","b","c"],[[1],[1],[1]])
        for counts,hashes,maps in (([100,91,75],["a","b","c"],[[1],[1],[1]]),
                                  ([100,90,76],["a","b","c"],[[1],[1],[1]]),
                                  ([100,90,75],["a","b","b"],[[1],[1],[1]]),
                                  ([100,90,75],["a","b","c"],[[1],[1],[2]])):
            with self.assertRaises(ValueError):verify_chain(counts,hashes,maps)

    def test_native_gate_fails_closed(self):
        row={"triangles":20,"lod_levels":0,"base_uv0_degenerate":0,"lod_uv0_degenerate":0}
        verify_receipt(row,20)
        for k in row:
            with self.assertRaises(ValueError):verify_receipt(dict(row,**{k:1}),20)

    def test_reuse_exact_authored_import_profile(self):
        verify_profile(PROFILE/"import-profile.txt")
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"asset.glb.import"
            p.write_text((PROFILE/"import-profile.txt").read_text().replace("meshes/generate_lods=false","meshes/generate_lods=true"))
            with self.assertRaises(ValueError):verify_profile(p)
