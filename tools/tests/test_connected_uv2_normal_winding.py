import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_normal_winding import select_targets

class WindingTargetTest(unittest.TestCase):
    def fixture(self):
        return {"negative_z_pixels":2,"localized":2,"ambiguous":0,"unlocated":0,
            "examples_truncated":False,"records":[{"owners":[{"polygon":5,"face_normal_dot":-.4}]},
            {"owners":[{"polygon":5,"face_normal_dot":-.2}]}]}
    def test_deduplicated(self):
        self.assertEqual(select_targets(self.fixture()),[5])
    def test_refuse_nonopposing_or_missing(self):
        for key in ("positive","missing","truncated"):
            a=copy.deepcopy(self.fixture())
            if key=="positive":a["records"][0]["owners"][0]["face_normal_dot"]=.2
            elif key=="missing":a["unlocated"]=1
            else:a["examples_truncated"]=True
            with self.assertRaises(ValueError):select_targets(a)
