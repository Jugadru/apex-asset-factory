"""GT material seam topology and LOD budget controls (no Blender dependency)."""
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.advanced_body_layout import design

HERE=Path(__file__).resolve().parents[1]/"asset_factory"

class MaterialSeamTests(unittest.TestCase):
    def test_gt_lod2_retains_cabin_only(self):
        r=json.loads((HERE/"demo_wheel_gt.json").read_text())
        levels=[{p["name"]:p for p in design(r,i)} for i in range(3)]
        self.assertEqual(levels[0]["Canopy"]["vertices"],levels[2]["Canopy"]["vertices"])
        self.assertEqual(levels[0]["Canopy"]["faces"],levels[2]["Canopy"]["faces"])
        self.assertLess(len(levels[1]["Canopy"]["vertices"]),len(levels[0]["Canopy"]["vertices"]))
        self.assertLess(len(levels[2]["BodyShell"]["vertices"]),len(levels[1]["BodyShell"]["vertices"]))
        self.assertLess(len(levels[1]["BodyShell"]["vertices"]),len(levels[0]["BodyShell"]["vertices"]))
        self.assertEqual(set(levels[0]),set(levels[2]))
    def test_endurance_cabin_stays_simplified(self):
        r=json.loads((HERE/"demo_wheel_endurance.json").read_text())
        counts=[len(next(p for p in design(r,i) if p["name"]=="Canopy")["vertices"]) for i in range(3)]
        self.assertGreater(counts[0],counts[1])
        self.assertGreater(counts[1],counts[2])
