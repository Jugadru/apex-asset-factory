import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.tangent_recovery import instrument


class TangentRecoveryTest(unittest.TestCase):
    def test_instrument_selects_control_or_transfer(self):
        script="func _run():\n    root.add_child(car)\n    quit()\n"
        self.assertIn("transfer.rebuild(car,reference,true)",instrument(script,True))
        self.assertIn("transfer.rebuild(car,reference,false)",instrument(script,False))
        self.assertTrue(instrument(script,True).endswith("    quit()\n"))

    def test_rejects_changed_entrypoint(self):
        for script in ("", "    root.add_child(car)\n"*2):
            with self.assertRaises(ValueError):instrument(script,True)
