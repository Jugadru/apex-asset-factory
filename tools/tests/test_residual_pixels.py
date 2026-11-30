import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.residual_pixels import locate,instrument

class ResidualPixelTest(unittest.TestCase):
    def test_exact_coordinates_and_channels(self):
        a=bytes([0,0,0,255]*4)
        b=bytearray(a);b[8]=81
        with patch("asset_factory.residual_pixels._decode",side_effect=[(a,"a"),(bytes(b),"b")]):
            self.assertEqual(locate(Path("a"),Path("b"),2,2),[{"x":0,"y":1,"reference":[0,0,0,255],"candidate":[81,0,0,255]}])

    def test_over_budget_refused(self):
        with patch("asset_factory.residual_pixels._decode",side_effect=[(bytes(8),"a"),(bytes([1]*8),"b")]):
            with self.assertRaises(ValueError):locate(Path("a"),Path("b"),2,1,limit=1)

    def test_control_and_intervention(self):
        script="    root.add_child(car)\n"
        self.assertIn("audit.apply(car,ref,true)",instrument(script,True))
        self.assertIn("audit.apply(car,ref,false)",instrument(script,False))
        with self.assertRaises(ValueError):instrument("",True)
