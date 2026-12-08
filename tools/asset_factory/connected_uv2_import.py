"""Stage explicit UV0 tangents and preserve the matching source LOD's draw order."""
import json
import shutil

from asset_factory.build import HERE, digest
from asset_factory.legacy_authored_chain import marker, require, strict_log
from asset_factory.legacy_authored_profile_probe import change_profile, profile_params
from asset_factory.legacy_compat_chain import compatibility_profile, verify_compatibility_profile
from asset_factory.secure_run import run
from asset_factory.serialized_tangents import append_tangents


def write_tangent_atlas(godot, reference, atlas, output, work):
    work.mkdir()
    (work / "project.godot").write_text('[application]\nconfig/name="UV2 tangent extraction"\n')
    shutil.copyfile(HERE / "prepack_tangents.gd", work / "prepack_tangents.gd")
    rows = work / "rows.json"
    log = strict_log(run([godot, "--headless", "--path", str(work), "--script",
                          "res://prepack_tangents.gd", "--", str(reference), str(rows)],
                         work, work / "prepack.log", 120))
    require("APEX_PREPACK_TANGENTS PASS" in log, "source tangents missing")
    payload, receipt = append_tangents(atlas.read_bytes(), reference.read_bytes(), json.loads(rows.read_text()))
    with output.open("xb") as stream:
        stream.write(payload)
    require(digest(output) == receipt["sha256"], "serialized tangent payload drift")
    return receipt


def import_ordered_atlas(godot, history, atlas, work, reference_sha, atlas_sha, triangles):
    work.mkdir()
    shutil.copyfile(history / "project.godot", work / "project.godot")
    reference = work / "reference"
    reference.mkdir()
    shutil.copyfile(history / "asset.glb", reference / "asset.glb")
    profile = compatibility_profile((history / "asset.glb.import").read_text())
    (reference / "asset.glb.import").write_text(profile)
    require(digest(reference / "asset.glb") == reference_sha, "wrong reference LOD")
    cmd = [godot, "--headless", "--editor", "--import", "--path", str(work)]
    strict_log(run(cmd, work, work / "reference-import.log", 120))
    verify_compatibility_profile(reference / "asset.glb.import")

    require(digest(atlas) == atlas_sha, "wrong atlas GLB")
    shutil.copyfile(atlas, work / "asset.glb")
    for script in ("connected_uv2_import.gd", "native_index_order.gd"):
        shutil.copyfile(HERE / script, work / script)
    settings = {"import_script/path": '"res://connected_uv2_import.gd"'}
    candidate_profile = change_profile(profile, settings)
    (work / "asset.glb.import").write_text(candidate_profile)
    log = strict_log(run(cmd, work, work / "import.log", 120))
    receipt = marker(log, "APEX_UV2_ORDER ")
    require(receipt["triangles"] == triangles, "incomplete order restoration")
    require(profile_params((work / "asset.glb.import").read_text()) == profile_params(candidate_profile),
            "ordered import profile drift")
    require(digest(reference / "asset.glb") == reference_sha and digest(work / "asset.glb") == atlas_sha,
            "ordered import source drift")
    return receipt
