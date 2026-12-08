import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory import production_asset_vault as v

class VaultTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"vault"
        self.root.mkdir(mode=0o700)
        self.lock=Path(self.temp.name)/"lock.json"
        self.data={}
        families={}
        for family in v.FAMILIES:
            levels=[]
            for level in range(3):
                data=b"glTF"+b"fixture-"+family.encode()+str(level).encode()
                self.data[(family,level)]=data
                levels.append({"level":level,"bytes":len(data),"sha256":v.sha(data)})
            families[family]={"levels":levels}
        raw=json.dumps({"schema":1,"source_sha":v.SOURCE,"native_run":v.RUN,
                        "approval":"PENDING_HUMAN_REVIEW","families":families}).encode()
        self.lock.write_bytes(raw)
        self.blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
        self.env=patch.dict(os.environ,{"CI":"","GITHUB_ACTIONS":""})
        self.env.start();self.addCleanup(self.env.stop)
        self.pin=patch.object(v,"LOCK_BLOB",self.blob)
        self.pin.start();self.addCleanup(self.pin.stop)

    def test_incremental_and_complete(self):
        vault=v.Vault(self.root,self.lock)
        self.assertEqual(vault.status()["verified"],0)
        for (family,level),data in self.data.items():
            src=Path(self.temp.name)/"source.glb";src.write_bytes(data)
            self.assertEqual(vault.deposit(family,level,src)["status"],"PASS")
            vault.deposit(family,level,src)
        self.assertEqual(vault.status()["status"],"PASS")
        self.assertEqual(vault.status()["verified"],9)

    def test_reject_bad_bytes_and_never_overwrite(self):
        vault=v.Vault(self.root,self.lock)
        src=Path(self.temp.name)/"source.glb"
        src.write_bytes(self.data[("gt",0)])
        with self.assertRaises(ValueError):vault.deposit("gt",1,src)
        vault.deposit("gt",0,src)
        dest=vault.object_path(vault.entries[("gt",0)])
        dest.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):vault.deposit("gt",0,src)
        self.assertEqual(dest.read_bytes(),b"corrupt")
        self.assertEqual(vault.status()["verified"],0)

    def test_reject_lock_change_and_public_context(self):
        with patch.dict(os.environ,{"GITHUB_ACTIONS":"true"}):
            with self.assertRaises(ValueError):v.Vault(self.root,self.lock)
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):v.Vault(self.root,self.lock)
        self.root.chmod(0o700)
        self.lock.write_bytes(self.lock.read_bytes()+b" ")
        with self.assertRaises(ValueError):v.Vault(self.root,self.lock)
