import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.persist_order import render_script,receipt

class PersistentOrderTest(unittest.TestCase):
    def test_capture_uses_only_saved_resource(self):
        script='var packed := load("res://asset.glb") as PackedScene'
        self.assertEqual(render_script(script),'var packed := load("res://ordered.scn") as PackedScene')
        with self.assertRaises(ValueError):render_script("")

    def test_receipt_fail_closed(self):
        good='APEX_PERSIST_ORDER {"status":"RELOAD_PASS","meshes":2}'
        self.assertEqual(receipt(good,"RELOAD_PASS")["meshes"],2)
        for bad in ("",good+"\nERROR: broken",good+"\n"+good):
            with self.assertRaises(ValueError):receipt(bad,"RELOAD_PASS")
