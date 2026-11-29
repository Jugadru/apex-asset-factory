"""Verify the file against the trusted production catalog before upload and after download."""
import argparse
import hashlib
import json
from pathlib import Path

from validate_glb import inspect

CATALOG = Path(__file__).resolve().parents[2] / "catalog"


def verify(path, asset_id, version):
    catalog = json.loads((CATALOG / "index.json").read_text())
    entries = [e for e in catalog["entries"] if (e["id"], e["version"]) == (asset_id, version)]
    if catalog["channel"] != "production" or len(entries) != 1:
        raise ValueError("Expected one production catalog entry")
    entry = entries[0]
    auth = json.loads((CATALOG / entry["authorization"]).read_text())
    if any(auth[k] != entry[k] for k in ("id", "version", "sha256")):
        raise ValueError("Authorization must identify the exact catalog artifact")
    if auth["decision"] != "authorize_distribution" or auth["distributor"] != "Jugadru/apex-asset-factory":
        raise ValueError("Expected distribution authorization for Apex Assets")
    if path.name != entry["file"] or path.stat().st_size != entry["bytes"]:
        raise ValueError("File name or size mismatch")
    if hashlib.sha256(path.read_bytes()).hexdigest() != auth["sha256"]:
        raise ValueError("File differs from the authorized artifact")
    report, _, _ = inspect(path, entry["triangle_budget"], entry["profile"])
    if report["sha256"] != entry["sha256"] or report["triangles"] != entry["triangles"]:
        raise ValueError("Factory evidence mismatch")
    return {"verification": "PASS", "id": asset_id, "version": version, "sha256": report["sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_id")
    parser.add_argument("version")
    parser.add_argument("glb", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.glb, args.asset_id, args.version)))
