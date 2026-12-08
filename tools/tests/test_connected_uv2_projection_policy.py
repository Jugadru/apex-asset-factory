import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_projection_policy import barycentric,select,classify

class ProjectionCandidateTests(unittest.TestCase):
    def candidate(self,**changes):
        return {"face":1,"distance_fraction":.01,"authored_dot":1.,"point_fraction":(0.,0.,0.),
                "source_normal":(0.,0.,1.),"direction":"test"}|changes
    def test_barycentric(self):
        self.assertEqual(barycentric((.25,.25,0),(0,0,0),(1,0,0),(0,1,0)),(.5,.25,.25))
        with self.assertRaises(ValueError):barycentric((2,0,0),(0,0,0),(1,0,0),(0,1,0))
        with self.assertRaises(ValueError):barycentric((0,0,0),(0,0,0),(1,0,0),(2,0,0))
    def test_range_and_orientation(self):
        self.assertEqual(select([self.candidate()],.005)["status"],"NO_CANDIDATE")
        self.assertEqual(select([self.candidate(authored_dot=-1)],.02)["status"],"NO_CANDIDATE")
        self.assertEqual(select([self.candidate()],.02)["status"],"CANDIDATE")
    def test_ambiguity(self):
        a=self.candidate();b=self.candidate(face=2,point_fraction=(.004,0,0))
        self.assertEqual(select([a,b],.02)["status"],"AMBIGUOUS")
        self.assertEqual(select([a,self.candidate(face=2)],.02)["status"],"CANDIDATE")
    def test_classification(self):
        self.assertEqual(classify(True,.2),"OUTSIDE_RANGE")
        self.assertEqual(classify(True,.01),"DIRECTION_OR_BOUNDARY")
        self.assertEqual(classify(False,0),"OPPOSITE_GEOMETRIC_NORMAL")
