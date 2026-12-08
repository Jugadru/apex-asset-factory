import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.production_identity_trials import field_delta,TRIALS,PRE_ATLAS

class ProductionIdentityTrialsTests(unittest.TestCase):
    def test_fixed_experiment(self):
        self.assertEqual(TRIALS,(("default-a",None),("default-b",None),("serial-a",1),("serial-b",1)))
        self.assertEqual(set(PRE_ATLAS),{("gt",1),("endurance",0),("endurance",1)})
    def test_float32_delta(self):
        next_one=struct.unpack("<f",struct.pack("<I",0x3f800001))[0]
        result=field_delta([(1.0,0.0)],[(next_one,-0.0)],"TEXCOORD_0")
        self.assertEqual(result["changed_rows"],1)
        self.assertEqual(result["changed_words"],2)
        self.assertEqual(result["max_abs_delta"],2**-23)
        self.assertEqual(result["status"],"DIFFERENT")
        self.assertEqual(field_delta([(1.0,0.0)],[(1.0,0.0)],"TEXCOORD_0")["status"],"EXACT")
    def test_index_and_count_drift(self):
        self.assertEqual(field_delta([(0,),(1,)],[(1,),(0,)],"indices")["changed_rows"],2)
        self.assertEqual(field_delta([(0,)],[],"indices")["status"],"COUNT_DRIFT")
