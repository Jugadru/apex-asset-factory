"""Synthetic geometry tests; not vehicle or native-engine evidence."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.paired_atlas_experiment import chart_groups, compare_layouts


class PairedAtlasTest(unittest.TestCase):
    def test_quad_keeps_shared_edge_and_improves_occupancy(self):
        pos=[(0,0,0),(1,0,0),(0,1,0),(1,1,0)]
        ids=[0,1,2,1,3,2]
        r=compare_layouts([(pos,ids)])
        self.assertEqual(r["triangles"],2)
        self.assertEqual(r["independent"]["vertex_rows"],6)
        self.assertEqual(r["paired"]["vertex_rows"],4)
        self.assertEqual(r["paired"]["shared_index_edges"],1)
        self.assertGreater(r["paired"]["occupied_uv_fraction"],r["independent"]["occupied_uv_fraction"])
        self.assertGreaterEqual(r["paired"]["min_cell_margin_px"],1.999)
        self.assertEqual(r["paired"]["subpixel_altitude_triangles"],0)
        self.assertEqual(r["promotion"],"BLOCKED")
        self.assertEqual(r,compare_layouts([(pos,ids)]))

    def test_index_seams_are_not_welded(self):
        pos=[(0,0,0),(1,0,0),(0,1,0),(1,0,0),(1,1,0),(0,1,0)]
        r=compare_layouts([(pos,[0,1,2,3,4,5])])
        self.assertEqual(r["paired"]["shared_index_edges"],0)
        self.assertEqual(r["paired"]["vertex_rows"],6)

    def test_nonmanifold_and_same_winding_are_not_paired(self):
        pos=[(0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,0,1)]
        for ids in ([0,1,2,1,0,3,0,1,4],[0,1,2,0,1,3]):
            self.assertTrue(all(g["edge"] is None for g in chart_groups(pos,ids)))

    def test_folded_pair_preserves_indexed_edge(self):
        pos=[(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
        ids=[0,1,2,1,0,3]
        r=compare_layouts([(pos,ids)])
        self.assertEqual(r["paired"]["shared_index_edges"],1)
        self.assertEqual(r["paired"]["vertex_rows"],4)

    def test_degenerate_geometry_fails(self):
        with self.assertRaises(ValueError):
            compare_layouts([([(0,0,0),(1,0,0),(2,0,0)],[0,1,2])])


if __name__=="__main__":
    unittest.main()
