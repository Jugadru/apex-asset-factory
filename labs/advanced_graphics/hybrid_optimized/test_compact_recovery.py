"""Byte-exact generator checks against locally qualified REV6 sources."""
import hashlib,tempfile,unittest
from pathlib import Path
from compact_recovery import prepare_native
class Test(unittest.TestCase):
    def test_exact_rev6(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            prepare_native(Path(__file__).resolve().parent/"native",out)
            for n,h in (("compact_color.gdshader","f6f9dc8f7939e574715af5b9ca1f1b43e9b5e176"),("compact512_scene.gd","0b3a1042366439d761fdc7984f456db04541bf38")):
                b=(out/n).read_bytes()
                self.assertEqual(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),h)
if __name__=="__main__":unittest.main(verbosity=2)
