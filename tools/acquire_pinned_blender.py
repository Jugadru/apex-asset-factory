"""Acquire the owner-pinned Blender archive, never substitute another build."""
import hashlib
from pathlib import Path
import os
import subprocess
import sys

EXPECTED_SHA = "03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc"
EXPECTED_SIZE = 400960200
PUBLISHER = ("https://cdn.builder.blender.org/download/daily/archive/"
             "blender-5.3.0-candidate%2Bv53.f78a5e153839-linux.x86_64-release.tar.xz")

def download(url, destination, limit):
    if not url.startswith("https://"):
        raise ValueError("HTTPS archive source required")
    # Do not emit URLs or response bodies, which may contain sensitive data.
    subprocess.run(["curl", "--fail", "--silent", "--location",
        "--proto", "=https", "--proto-redir", "=https", "--tlsv1.2",
        "--retry", "2", "--max-time", "300", "--max-filesize", str(limit),
        "--output", str(destination), "--url", url],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=950)

def validate(path, expected_sha, expected_size):
    if not path.is_file() or path.is_symlink():
        raise ValueError("archive missing or not regular")
    size = path.stat().st_size
    if size != expected_size:
        raise ValueError(f"archive size mismatch: {size} bytes; expected {expected_size}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected_sha:
        raise ValueError("archive SHA-256 mismatch")

def acquire(workspace, mirror, *, expected_sha=EXPECTED_SHA, expected_size=EXPECTED_SIZE,
            publisher=PUBLISHER, fetch=download, report=print):
    workspace = Path(workspace)
    final = workspace / "blender.tar.xz"
    partial = workspace / "blender.tar.xz.partial"
    checksum = workspace / "blender.publisher.sha256"
    if any(p.exists() or p.is_symlink() for p in (final, partial, checksum)):
        raise ValueError("fresh runtime workspace required")
    routes = [("maintainer mirror", mirror)] if mirror else []
    routes.append(("official publisher", publisher))
    for label, url in routes:
        try:
            if label == "official publisher":
                fetch(publisher + ".sha256", checksum, 4096)
                fields = checksum.read_text(encoding="ascii").split()
                if not fields or fields[0].lower() != expected_sha:
                    raise ValueError("publisher checksum does not identify pinned archive")
            fetch(url, partial, expected_size)
            validate(partial, expected_sha, expected_size)
            partial.rename(final)
            report(f"APEX_BLENDER_ARCHIVE PASS source={label} bytes={expected_size} sha256={expected_sha}")
            return final
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            reason = str(exc) if type(exc) is ValueError else type(exc).__name__
            report(f"APEX_BLENDER_SOURCE_REJECTED source={label} reason={reason}")
        finally:
            partial.unlink(missing_ok=True)
            checksum.unlink(missing_ok=True)
    raise ValueError("Pinned Blender unavailable: restore APEX_BLENDER_PINNED_ARCHIVE_URL to the exact archive")

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: acquire_pinned_blender.py RUNNER_TEMP")
    try:
        acquire(sys.argv[1], os.environ.get("BLENDER_ARCHIVE_MIRROR", ""))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"APEX_RUNTIME_BLOCKED {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
