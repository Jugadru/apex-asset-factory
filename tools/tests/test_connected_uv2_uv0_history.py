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
