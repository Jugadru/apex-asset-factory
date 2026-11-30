import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.paired_atlas_experiment import chart_groups, adaptive_chart, pack_chart, compare_layouts, _min_height, check_pair


class AdaptiveAtlasTest(unittest.TestCase):
    def test_skinny_pair_regularized_without_splitting_edge(self):
        pos=[(0.,0.,0.),(1.,0.,0.),(.5,.0001,0.),(.5,-.0001,0.)]
        ids=[0,1,2,1,0,3]
        group=chart_groups(pos,ids)[0]
        old=pack_chart(group,0,64,2048)
        self.assertLess(_min_height(old,2048),1)
        new,blend,stretch=adaptive_chart(group,0,64,2048,ids)
        self.assertGreater(blend,0)
        self.assertGreater(stretch,1)
        self.assertGreaterEqual(_min_height(new,2048),1.25)
        check_pair(ids,group,new)
        self.assertEqual((new,blend,stretch),adaptive_chart(group,0,64,2048,ids))

    def test_good_chart_unchanged(self):
        pos=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)]
        ids=[0,1,2]
        g=chart_groups(pos,ids)[0]
        self.assertEqual(adaptive_chart(g,0,64,2048,ids),(pack_chart(g,0,64,2048),0.,1.))

    def test_comparison_records_distortion_and_keeps_triangles(self):
        pos=[(0.,0.,0.),(1.,0.,0.),(.5,.00001,0.)]
        ids=[0,1,2]
        r=compare_layouts([(pos,ids)],2048,adaptive=True)
        self.assertEqual(r["triangles"],1)
        self.assertEqual(r["paired"]["subpixel_altitude_triangles"],0)
        self.assertEqual(r["adaptive_uv2"]["adjusted_charts"],1)
        self.assertEqual(r["promotion"],"BLOCKED")


if __name__=="__main__":
    unittest.main()
