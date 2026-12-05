"""Historical receipts guard only; never a fresh native execution."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "docs" / "new-attempt-baseline.json"


class NewAttemptBaselineTest(unittest.TestCase):
    def test_historical_evidence_is_unchanged(self):
        lock = json.loads(LOCK.read_text())
        self.assertEqual(lock["candidate"], "0.3.0.3B")
        self.assertEqual(lock["baseline_version"], "0.3.0.3.1")
        self.assertEqual(lock["promotion"], "BLOCKED")
        self.assertEqual(lock["native_candidate"], "NOT_RUN")
        self.assertEqual(len(lock["historical_evidence_git_blobs"]), 8)
        for path, expected in lock["historical_evidence_git_blobs"].items():
            raw = (ROOT / path).read_bytes()
            header = ("blob %d" % len(raw)).encode() + bytes([0])
            self.assertEqual(hashlib.sha1(header + raw).hexdigest(), expected, path)

    def test_registered_visual_paths_all_sixteen_levels(self):
        paths = ("evidence/next-gen-editor-import/equivalence.json",
                 "evidence/next-gen-endurance-e04/equivalence.json")
        a, b = [json.loads((ROOT / p).read_text()) for p in paths]
        self.assertEqual(set(a), {"gt", "monoposto-2012", "monoposto-moderno"})
        groups = list(a.values()) + [b]
        for group in groups:
            self.assertEqual(len(group), 4)
            for row in group.values():
                for key in ("repeat", "portable", "editor", "native", "portable-scene"):
                    item = row[key]
                    self.assertEqual(item["pixel_identity"], "PASS")
                    self.assertIs(item["png_sha256_equal"], True)
                    self.assertEqual(item["changed_pixels"], 0)
                    self.assertEqual(item["max_channel_delta"], 0)

    def test_registered_native_lod_geometry(self):
        paths = ["evidence/next-gen-editor-import/" + k + "/godot-native.json"
                 for k in ("gt", "monoposto-2012", "monoposto-moderno")]
        paths.append("evidence/next-gen-endurance-e04/godot-native.json")
        for path in paths:
            r = json.loads((ROOT / path).read_text())
            self.assertEqual(r["status"], "PASS")
            self.assertEqual(r["problems"], [])
            levels = r["geometry"]
            self.assertEqual(len(levels), 4)
            counts = [x["triangles"] for x in levels]
            self.assertTrue(all(a > b > 0 for a,b in zip(counts, counts[1:])))
            for level in levels:
                for key in ("automatic_lods", "degenerate_uv0", "invalid_tangents", "subpixel_uv2"):
                    self.assertEqual(level[key], 0, path + ":" + key)
                self.assertGreaterEqual(level["min_uv2_altitude_px"], 1.0)


if __name__ == "__main__":
    unittest.main()
