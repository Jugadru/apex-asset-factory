import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from acquire_pinned_blender import acquire

class PinnedBlenderAcquisitionTest(unittest.TestCase):
    def simulate(self, mirror_bytes, official_bytes, *, publisher_matches=True):
        payload=b"synthetic fixture archive"
        sha=hashlib.sha256(payload).hexdigest()
        calls=[]; messages=[]
        def fetch(url,path,limit):
            calls.append(url)
            if url.endswith(".sha256"):
                path.write_text(sha if publisher_matches else "0"*64)
            elif url.endswith("mirror"):
                if mirror_bytes is None: raise subprocess.CalledProcessError(22,"curl")
                path.write_bytes(mirror_bytes)
            else:
                path.write_bytes(official_bytes)
        with tempfile.TemporaryDirectory() as tmp:
            w=Path(tmp)
            try:
                final=acquire(w,"https://test.invalid/mirror",expected_sha=sha,
                    expected_size=len(payload),publisher="https://test.invalid/official",
                    fetch=fetch,report=messages.append)
                observed=final.read_bytes()
            except ValueError:
                observed=None
                self.assertFalse((w/"blender.tar.xz").exists())
            self.assertFalse((w/"blender.tar.xz.partial").exists())
            self.assertFalse((w/"blender.publisher.sha256").exists())
        return payload,observed,calls,messages

    def test_exact_mirror(self):
        p,actual,calls,_=self.simulate(b"synthetic fixture archive",b"wrong")
        self.assertEqual(actual,p)
        self.assertEqual(len(calls),1)

    def test_html_mirror_falls_back_to_pinned_publisher(self):
        p,actual,calls,logs=self.simulate(b"<html>",b"synthetic fixture archive")
        self.assertEqual(actual,p)
        self.assertEqual(len(calls),3)
        self.assertIn("size mismatch",logs[0])

    def test_same_size_wrong_sha_rejected(self):
        p,actual,calls,logs=self.simulate(b"x"*len(b"synthetic fixture archive"),b"wrong")
        self.assertIsNone(actual)
        self.assertIn("SHA-256 mismatch",logs[0])

    def test_official_checksum_mismatch_stops_before_download(self):
        _,actual,calls,_=self.simulate(None,b"synthetic fixture archive",publisher_matches=False)
        self.assertIsNone(actual)
        self.assertEqual(len(calls),2)
