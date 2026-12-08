"""Owner-only offline content-addressed vault for locked 03B GLBs.

No network access, public artifact upload, approval, promotion or Git writes.
The caller supplies an existing private directory on durable local storage.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
FAMILIES=("2012","gt","endurance")
SOURCE="20d452a3e4a4620c77153872848954041f18d4b1"
RUN=47890157754
LOCK_BLOB="2654d8df462f4d6facd6d682eeea6dec82025a4b"

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(data):return hashlib.sha256(data).hexdigest()

def private_directory(root):
    require(not os.environ.get("GITHUB_ACTIONS") and not os.environ.get("CI"),
            "vault is disabled on CI; use the owner's durable private computer")
    path=Path(root).absolute()
    require(path==path.resolve(strict=True) and path.is_dir(),"existing non-symlink vault directory")
    require(path!=ROOT and ROOT not in path.parents,"vault must be outside source checkout")
    require(not any((p/".git").exists() for p in (path,*path.parents)),"vault must be outside Git repositories")
    mode=path.stat()
    require(mode.st_uid==os.getuid() and stat.S_IMODE(mode.st_mode)&0o077==0,
            "vault must be owner-only (chmod 700)")
    return path

def regular_bytes(path,max_bytes):
    path=Path(path)
    require(path.is_file() and not path.is_symlink(),"regular file required")
    require(0<path.stat().st_size<=max_bytes,"file size outside bound")
    data=path.read_bytes()
    require(0<len(data)<=max_bytes,"read size outside bound")
    return data

def durable_write(path,data):
    # Never replace a stored object, even if the existing copy is corrupt.
    if path.exists() or path.is_symlink():
        require(regular_bytes(path,len(data))==data,"existing vault object differs")
        return
    fd,name=tempfile.mkstemp(prefix=".pending-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.link(name,path)
        d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:os.unlink(name)
    require(regular_bytes(path,len(data))==data,"vault reread drift")

class Vault:
    def __init__(self,root,lock_path):
        self.root=private_directory(root)
        raw=regular_bytes(lock_path,1024*1024)
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()==LOCK_BLOB,
                "production lock blob differs from original")
        lock=json.loads(raw)
        require(lock["schema"]==1 and lock["source_sha"]==SOURCE and lock["native_run"]==RUN
                and lock["approval"]=="PENDING_HUMAN_REVIEW","wrong production review lock")
        require(set(lock["families"])==set(FAMILIES),"incomplete family lock")
        self.entries={}
        for family in FAMILIES:
            levels=lock["families"][family]["levels"]
            require([x["level"] for x in levels]==[0,1,2],"incomplete level lock")
            for row in levels:
                require(re.fullmatch("[a-f0-9]{64}",row["sha256"]) is not None
                        and type(row["bytes"]) is int and 12<=row["bytes"]<=64*1024*1024,
                        "invalid lock entry")
                self.entries[(family,row["level"])]=row
        require(len({r["sha256"] for r in self.entries.values()})==9,"aliased locked GLBs")
        self.lock_sha=sha(raw)
        durable_write(self.root/("lock-"+self.lock_sha+".json"),raw)

    def object_path(self,row):
        return self.root/(row["sha256"]+".glb")

    def deposit(self,family,level,source):
        row=self.entries[(family,level)]
        data=regular_bytes(source,row["bytes"])
        require(len(data)==row["bytes"] and data[:4]==b"glTF" and sha(data)==row["sha256"],
                "source does not match immutable GLB lock")
        dest=self.object_path(row)
        durable_write(dest,data)
        require(sha(regular_bytes(dest,row["bytes"]))==row["sha256"],"vault verification failed")
        return {"status":"PASS","family":family,"level":level,"sha256":row["sha256"],
                "bytes":len(data),"storage":"OWNER_LOCAL","publication":"BLOCKED","promotion":"BLOCKED"}

    def status(self):
        rows=[]
        for (family,level),entry in self.entries.items():
            path=self.object_path(entry)
            status="MISSING"
            if path.exists() or path.is_symlink():
                try:
                    data=regular_bytes(path,entry["bytes"])
                    status="PASS" if len(data)==entry["bytes"] and data[:4]==b"glTF" and sha(data)==entry["sha256"] else "FAIL"
                except (OSError,ValueError):status="FAIL"
            rows.append({"family":family,"level":level,"sha256":entry["sha256"],"status":status})
        count=sum(x["status"]=="PASS" for x in rows)
        return {"schema":1,"status":"PASS" if count==9 else "INCOMPLETE",
                "verified":count,"expected":9,"lock_sha256":self.lock_sha,"entries":rows,
                "approval":"PENDING_HUMAN_REVIEW","publication":"BLOCKED","promotion":"BLOCKED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault-root",type=Path,required=True)
    p.add_argument("--lock",type=Path,default=ROOT/"docs/production-03b-review-lock.json")
    p.add_argument("--deposit",nargs=3,metavar=("FAMILY","LOD","GLB"))
    args=p.parse_args()
    vault=Vault(args.vault_root,args.lock)
    if args.deposit:
        family,level,path=args.deposit
        print(json.dumps(vault.deposit(family,int(level),Path(path)),sort_keys=True))
    result=vault.status()
    print(json.dumps(result,indent=2,sort_keys=True))
    return int(result["status"]!="PASS")

if __name__=="__main__":sys.exit(main())
