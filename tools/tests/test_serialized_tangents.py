import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.serialized_tangents import match


class SerializedTangentsTest(unittest.TestCase):
    def fixture(self):
        k=[(0.,0.,0.,0.,0.,1.,0.,0.),(1.,0.,0.,0.,0.,1.,1.,0.),(0.,1.,0.,0.,0.,1.,0.,1.)]
        t=(1.,0.,0.,1.)
        return k,{"rows":[list(x+t) for x in k],"indices":[2,0,1]}

    def test_winding_independent_correspondence(self):
        k,r=self.fixture()
        self.assertEqual(match(k,[0,1,2],r),[(1.,0.,0.,1.)]*3)

    def test_refuses_missing_corner_or_bad_tangent(self):
        k,r=self.fixture()
        r["rows"][0][0]=.5
        with self.assertRaises(ValueError):match(k,[0,1,2],r)
        k,r=self.fixture();r["rows"][0][8]=0
        with self.assertRaises(ValueError):match(k,[0,1,2],r)

    def test_refuses_conflicting_duplicate_face(self):
        k,r=self.fixture()
        r["rows"] += [list(x+(-1.,0.,0.,1.)) for x in k]
        r["indices"] += [3,4,5]
        with self.assertRaises(ValueError):match(k,[0,1,2,0,1,2],r)
