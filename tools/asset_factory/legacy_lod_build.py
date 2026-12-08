"""Build index-only automatic LOD ladders on a freshly imported candidate."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from asset_factory.build import HERE
from asset_factory.secure_run import run
from asset_factory.validate_glb import require

SIMPLIFIER_SHA = "c3098ee4cb4fc242b84f064c88898e76e44bf58b0e1f693507f323c08cdbb5ed"


def install(staging, godot, case):
    module = Path(os.environ["APEX_MESHOPTIMIZER_MODULE"]).resolve(strict=True)
    require(hashlib.sha256(module.read_bytes()).hexdigest() == SIMPLIFIER_SHA, "meshoptimizer SHA-256 mismatch")
    targets = HERE / "legacy_lod_targets.json"
    policy = json.loads(targets.read_text())[case]["surfaces"]
    for name in ("legacy_lod_fingerprint.gd","legacy_lod_surface.gd","legacy_lod_import.gd"):
        shutil.copyfile(HERE/name, staging/name)
    source = staging/"legacy-lod-input.json"
    log = run([godot,"--headless","--path",str(staging),"--script","res://legacy_lod_surface.gd",
               "--",str(source)],staging,staging/"legacy-lod-export.log",120)
    require("ERROR:" not in log, "native LOD source export failed")
    intermediate = staging/"legacy-lod-indices.json"
    subprocess.run(["node",str(HERE/"build_legacy_lods.mjs"),str(module),str(source),
                    str(targets),case,str(intermediate)],check=True,timeout=300)
    generated = json.loads(intermediate.read_text())
    plan = {name:{"fingerprint":row["fingerprint"],"levels":generated.get(name,[])}
            for name,row in json.loads(source.read_text()).items()}
    (staging/"legacy_lod_plan.json").write_text(json.dumps(plan,separators=(",",":")))
    profile = staging/"asset.glb.import"
    text = profile.read_text()
    old = 'import_script/path=""'
    require(text.count(old)==1,"unexpected GLB import profile")
    profile.write_text(text.replace(old,'import_script/path="res://legacy_lod_import.gd"'))
    # A changed profile alone is insufficient to invalidate an editor import.
    log = run([godot,"--headless","--editor","--path",str(staging),"--import",
               "--reimport","res://asset.glb"],staging,staging/"legacy-lod-import.log",150)
    expected = sum(map(len,policy.values()))
    require("ERROR:" not in log and f"APEX_LEGACY_LOD_IMPORT {expected}" in log.splitlines(),
            "corrected native LOD table missing")
    (staging/"legacy-lod-case.txt").write_text(case)
