import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"next_gen"))
try:
    spec=importlib.util.spec_from_file_location("batch_fleet_inventory",ROOT/"next_gen/vehicle_batch_inventory.py")
    inventory=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inventory)
finally:
    sys.path.pop(0)

class BatchFleetTests(unittest.TestCase):
    def test_fleet_lock(self):
        lock=inventory.FLEET_LOCK
        self.assertEqual(set(lock["families"]),{"gt","monoposto-2012","monoposto-moderno","endurance"})
        hashes=[h for f in lock["families"].values() for h in f["glb_sha256"]]
        self.assertEqual(len(set(hashes)),16)
        self.assertTrue(all(len(h)==64 and all(c in "0123456789abcdef" for c in h) for h in hashes))

    def test_preflight_checks_every_input(self):
        families={k:v["directory"] for k,v in inventory.FLEET_LOCK["families"].items()}
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            for name in families.values():
                (root/name).mkdir()
            with patch.object(inventory,"pinned_file") as check:
                inventory.preflight(root,families)
                self.assertEqual(check.call_count,20)
            with self.assertRaises(ValueError):
                inventory.preflight(root,families)

    def test_bridge_rejects_mismatch(self):
        family="endurance"
        entry=inventory.FLEET_LOCK["families"][family]
        receipt={"vehicle":family,"portable":"BYTE_IDENTICAL","source_manifest_sha256":entry["manifest_sha256"],
                 "levels":[{"level":i,"path":f"godot/assets/apex-{family}-lod{i}.glb","sha256":h}
                           for i,h in enumerate(entry["glb_sha256"])]}
        inventory.validate_bridge(family,receipt)
        for key,value in (("sha256","0"*64),("path","../other.glb"),("level",3)):
            altered=copy.deepcopy(receipt)
            altered["levels"][0][key]=value
            with self.assertRaises(ValueError):
                inventory.validate_bridge(family,altered)
