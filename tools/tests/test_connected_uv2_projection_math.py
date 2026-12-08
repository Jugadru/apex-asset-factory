import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_math import expected,angular_error,MAX_ANGLE_DEG

class ProjectionOracleTest(unittest.TestCase):
    def test_quantized_analytic_directions(self):
        for slope in (0,.25,-.25):
            rgb=[round((x+1)*.5*255)/255 for x in expected(slope)]
            self.assertLessEqual(angular_error(rgb,slope),MAX_ANGLE_DEG)
    def test_wrong_slope_rejected(self):
        rgb=[(x+1)*.5 for x in expected(.25)]
        self.assertGreater(angular_error(rgb,-.25),20)
    def test_inverted_and_zero(self):
        self.assertAlmostEqual(angular_error([.5,.5,0],0),180)
        with self.assertRaises(ValueError):angular_error([.5,.5,.5],0)
