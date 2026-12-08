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

    def test_archival_repair_provenance(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_identity_trials as t
        mapping={4:("Mirror_L",0,0,1),8:("RearDiffuser",0,0,1)}
        a,b,c,d=[struct.pack("<f",v) for v in (.25,.2500000298023224,.5,.5000000596046448)]
        files={"reference":(b"HEAD"+a+c+b"TAIL",mapping),
               "one":(b"HEAD"+b+c+b"TAIL",mapping),
               "two":(b"HEAD"+a+d+b"TAIL",mapping),
               "recovered":(b"HEAD"+b+d+b"TAIL",mapping)}
        target=hashlib.sha256(files["recovered"][0]).hexdigest()
        with patch.object(t,"uv_offsets",side_effect=lambda path,budget:files[path]):
            r=t.verify_observed_repaired("reference","recovered",["one","two"],1,target)
            self.assertEqual(r["status"],"PASS")
            self.assertEqual(len(r["changed_words"]),2)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one"],1,target)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one","two"],1,"0"*64)
            files["recovered"]=(b"FAIL"+b+d+b"TAIL",mapping)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one","two"],1,hashlib.sha256(files["recovered"][0]).hexdigest())
