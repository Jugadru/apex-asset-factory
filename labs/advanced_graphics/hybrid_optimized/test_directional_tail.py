import hashlib,json,tempfile,unittest
from pathlib import Path
import numpy as np
from directional_tail import add_bounds,prepare_native
class Archive:
    def __init__(self,rows,mapping):self.rows=rows;self.mapping=mapping
    def read(self,n):return json.dumps(self.rows if n.endswith("frame-audit.json") else self.mapping).encode()
class Tests(unittest.TestCase):
    def make(self,p):
        raw=np.zeros((4,2,4),np.float32).tobytes()
        (p/"lookup.raw").write_bytes(raw)
        (p/"manifest.json").write_text(json.dumps({"metadata_width":2,"bytes":len(raw),"files":{"lookup.raw":hashlib.sha256(raw).hexdigest()}}))
        return raw
    def inputs(self):
        return [{"uv":[.1,.2,.4,.6,.2,.9],"ids":[0,1,2]}],[{"chart":1,"surface":0,"faces":[0]}]
    def test_bounds(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);old=self.make(p);rows,m=self.inputs()
            r=add_bounds(Archive(rows,m),"",1,p)
            raw=(p/"lookup.raw").read_bytes()
            self.assertEqual(raw[:len(old)],old)
            self.assertEqual(r["metadata_height"],5)
            self.assertEqual(r["bytes"],len(raw))
            np.testing.assert_allclose(np.frombuffer(raw,np.float32).reshape(5,2,4)[4,1],[.1,.2,.4,.9])
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.make(p);rows,m=self.inputs()
            with self.assertRaises(ValueError):add_bounds(Archive(rows,m+m),"",1,p)
    def test_missing(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.make(p);rows,m=self.inputs()
            with self.assertRaises(ValueError):add_bounds(Archive(rows,[]),"",1,p)
    def test_corrupt(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.make(p);(p/"lookup.raw").write_bytes(b"bad")
            rows,m=self.inputs()
            with self.assertRaises(ValueError):add_bounds(Archive(rows,m),"",1,p)
    def test_source_generation(self):
        src=Path(__file__).resolve().parent/"native"
        with tempfile.TemporaryDirectory() as x,tempfile.TemporaryDirectory() as y:
            a,b=Path(x),Path(y)
            prepare_native(src,a);prepare_native(src,b)
            self.assertEqual(len(list(a.iterdir())),4)
            for p in a.iterdir():self.assertEqual(p.read_bytes(),(b/p.name).read_bytes())
            shader=(a/"directional_tail.gdshader").read_text()
            self.assertIn("clamp(original_uv+span*offset,bounds.xy,bounds.zw)",shader)
            self.assertNotIn("fallback_col",shader)
            self.assertIn("n=normalize(mix(n,tn,w));",shader)
if __name__=="__main__":unittest.main(verbosity=2)
