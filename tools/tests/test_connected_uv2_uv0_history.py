import sys
from pathlib import Path
import unittest
import itertools
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.connected_uv2_uv0_history import grouped_choices

class UVHistoryTests(unittest.TestCase):
    def test_observed_component_blocks(self):
        a,b,c,d=(x.to_bytes(4,"little") for x in (1,2,3,4))
        items=[("a",None,a+b+a,None),("b",None,c+d+a,None),
               ("c",None,a+b+c,None)]
        choices=[(0,[a,c]),(4,[b,d]),(8,[a,c])]
        mapping={0:("A",0,0,0),4:("A",0,1,0),8:("B",0,0,0)}
        for method in ("component","correlation","component_correlation"):
            blocks=grouped_choices(items,choices,mapping,method)
            self.assertEqual(sorted(o for offs,_ in blocks for o in offs),[0,4,8])
            generated=set()
            for v in itertools.product(*(vals for _,vals in blocks)):
                buf=bytearray(12)
                for (offs,_),vec in zip(blocks,v):
                    for off,x in zip(offs,vec):buf[off:off+4]=x
                generated.add(bytes(buf))
            self.assertEqual(generated,{a+b+a,c+d+a,a+b+c,c+d+c})
            self.assertNotIn(a+d+a,generated)
    def test_empty_variation(self):
        self.assertEqual(grouped_choices([("a",None,b"1234",{})],[],{},"component"),[])

class HistoricalLockTests(unittest.TestCase):
    def test_manifest_observed_values_and_scope(self):
        import json
        from asset_factory.connected_uv2_historical_uv0_lock import LOCK,HISTORICAL
        m=json.loads(LOCK.read_text())
        self.assertEqual(m["expected_sha256"],HISTORICAL)
        self.assertEqual(len(m["words"]),120)
        self.assertEqual(len({w["offset"] for w in m["words"]}),120)
        self.assertEqual(len({w["corner"][0] for w in m["words"]}),8)
        for w in m["words"]:
            self.assertIn(w["historical"],w["observed"])
            self.assertTrue(all(len(bytes.fromhex(v))==4 for v in w["observed"]))

    def test_fail_closed_reconstruction(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import connected_uv2_historical_uv0_lock as h
        raw=b"HEAD"+bytes.fromhex("01020304")+b"TAIL"
        expected=b"HEAD"+bytes.fromhex("05060708")+b"TAIL"
        mapping={4:("box",0,0,0)}
        sha=hashlib.sha256(expected).hexdigest()
        lock={"schema":1,"expected_sha256":sha,
              "masked_layout_sha256":hashlib.sha256(b"HEAD"+b"\0"*4+b"TAIL").hexdigest(),
              "words":[{"offset":4,"corner":["box",0,0,0],"observed":["01020304","05060708"],
                        "historical":"05060708"}]}
        with patch.object(h,"HISTORICAL",sha):
            actual,changes=h.reconstruct(raw,mapping,lock)
            self.assertEqual(actual,expected)
            self.assertEqual(len(changes),1)
            self.assertEqual(h.reconstruct(expected,mapping,lock),(expected,[]))
            with self.assertRaises(ValueError):h.reconstruct(b"HEAD"+b"ABCD"+b"TAIL",mapping,lock)
            with self.assertRaises(ValueError):h.reconstruct(b"FAIL"+raw[4:],mapping,lock)
            with self.assertRaises(ValueError):h.reconstruct(raw,{4:("other",0,0,0)},lock)
