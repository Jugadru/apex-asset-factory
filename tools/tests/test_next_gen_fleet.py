"""Contract checks for the four-vehicle native roster; no real package/native claim."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
NEXT = ROOT / "next_gen"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(NEXT))
import fleet
import integrate


class NextGenFleetTest(unittest.TestCase):
    def test_all_runner_rosters_share_one_authority(self):
        expected = {"gt":"APEX-GT-RC3", "monoposto-2012":"APEX-2012-C02",
                    "monoposto-moderno":"APEX-MODERNO-M01", "endurance":"APEX-ENDURANCE-E04"}
        self.assertEqual(fleet.VEHICLES, expected)
        self.assertIs(integrate.VEHICLES, fleet.VEHICLES)
        for mode, values in (("names", list(expected)),
                             ("pairs", [f"{k}:{v}" for k,v in expected.items()])):
            out = subprocess.check_output([sys.executable, str(NEXT/"fleet.py"), mode], text=True)
            self.assertEqual(out.split(), values)
        for name in ("integration_native.sh", "verify_editor_import.sh",
                     "portable_scene.sh", "verify_bundled.sh", "reproducibility.sh"):
            script = NEXT/name
            subprocess.run(["bash","-n",str(script)], check=True)
            self.assertIn("next_gen/fleet.py", script.read_text())

    def test_exact_e04_game_inputs_and_legacy_locks(self):
        lock = json.loads((NEXT/"integration-lock.json").read_text())
        receipt = json.loads((ROOT/"evidence/next-gen-endurance-e04/homologation.json").read_text())
        pinned = json.loads((NEXT/"endurance-e04-inputs.json").read_text())
        self.assertEqual(set(lock), set(fleet.VEHICLES))
        self.assertEqual(lock["gt"], "d4461f79520ec3c92832401ad26c7b0d5d62a12ab85846a7856174360cf475aa")
        self.assertEqual(lock["monoposto-2012"], "d1505e4ae1c4388473e95ce22fbb1fef8cf105fc3a9153df9a521596fff67265")
        self.assertEqual(lock["monoposto-moderno"], "7e185053fc8a631cff65388c2bd2798aaab9000732f245a36c3309bd7e3797a3")
        self.assertEqual(lock["endurance"], pinned["files"]["MANIFESTO.json"])
        self.assertEqual(lock["endurance"], receipt["artistic_approval"]["manifest_sha256"])
        self.assertEqual(pinned["source_commit"], receipt["game_validation"]["commit"])
        self.assertEqual(len(pinned["files"]), 8)
        for level in range(4):
            self.assertRegex(pinned["files"][f"godot/assets/apex-endurance-lod{level}.glb"], r"^[0-9a-f]{64}$")

    def test_bad_e04_manifest_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"source"
            src.mkdir()
            (src/"MANIFESTO.json").write_text("{}")
            dst = Path(tmp)/"out"
            with self.assertRaisesRegex(ValueError, "Unexpected release manifest"):
                integrate.stage(src,dst,"endurance")
            self.assertFalse(dst.exists())

    def test_e04_wrong_pinned_glb_rejected_even_if_manifest_gate_mocked(self):
        pinned = json.loads((NEXT/"endurance-e04-inputs.json").read_text())["files"]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"source"
            src.mkdir()
            (src/"MANIFESTO.json").write_text(json.dumps({"artifacts":[]}))
            dst = Path(tmp)/"out"
            with patch.object(integrate,"digest",return_value=pinned["MANIFESTO.json"]):
                with self.assertRaisesRegex(ValueError,"E04 approved input mismatch"):
                    integrate.stage(src,dst,"endurance")
            self.assertFalse(dst.exists())


if __name__ == "__main__":
    unittest.main()
