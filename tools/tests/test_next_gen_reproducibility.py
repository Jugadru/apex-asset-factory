"""Shell orchestration tests using fake engines; no native vehicle claim."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
VEHICLES = ("gt", "monoposto-2012", "monoposto-moderno", "endurance")


class NextGenReproducibilityTest(unittest.TestCase):
    def run_case(self, *, changed=False, wrong_bridge=False, unequal=False):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            results = w / "results"
            for vehicle in VEHICLES:
                stage = results / vehicle
                for folder in ("godot/assets", "logs", "reports"):
                    (stage / folder).mkdir(parents=True)
                rows = []
                for level in range(4):
                    stem = f"apex-{vehicle}-lod{level}"
                    raw = stem.encode()
                    path = f"godot/assets/{stem}.glb"
                    (stage / path).write_bytes(raw)
                    (stage / f"{stem}.blend").write_bytes(raw + (b"changed" if changed and vehicle == "gt" and level == 0 else b""))
                    sha = hashlib.sha256(raw).hexdigest()
                    if wrong_bridge and vehicle == "gt" and level == 0:
                        sha = "0" * 64
                    rows.append({"level": level, "path": path, "sha256": sha})
                (stage / "reports/bridge.json").write_text(json.dumps({"portable":"BYTE_IDENTICAL","levels":rows}))
            blender = w / "blender"
            blender.write_text('#!/bin/bash\nset -eu\nsource="$2"\nout="${@: -1}"\ncp "$source" "$out"\n' +
                               ('if [[ "$out" == *apex-gt-lod0-b.glb ]]; then printf x >> "$out"; fi\n' if unequal else ''))
            godot = w / "godot"
            godot.write_text("#!/bin/bash\nexit 0\n")
            for engine in (blender, godot):
                engine.chmod(0o700)
            run = subprocess.run(["bash", str(ROOT / "next_gen/reproducibility.sh"), str(results), str(blender), str(godot)],
                                 capture_output=True, text=True, timeout=30)
            reports = {v: (results / v / "reports/re-export.txt").read_text()
                       for v in VEHICLES if (results / v / "reports/re-export.txt").exists()}
            return run, reports

    def test_exact_reference_and_repeat_pass_all_sixteen(self):
        run, reports = self.run_case()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(reports), 4)
        self.assertEqual(sum(s.count(" PASS\n") for s in reports.values()), 16)

    def test_identical_wrong_reexports_fail(self):
        run, reports = self.run_case(changed=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("0 FAIL\n", reports["gt"])
        self.assertEqual(sum(s.count(" PASS\n") for s in reports.values()), 15)

    def test_different_repeat_fails(self):
        run, reports = self.run_case(unequal=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("0 FAIL\n", reports["gt"])

    def test_wrong_bridge_blocks_before_export(self):
        run, reports = self.run_case(wrong_bridge=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Staged source does not match bridge receipt", run.stderr)
        self.assertNotIn("PASS", reports.get("gt", ""))
