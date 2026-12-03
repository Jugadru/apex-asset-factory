# Runtime inventory — verified local archives

| Tool | Archive supplied by owner | SHA256 computed locally |
|---|---|---|
| Blender 5.3.0 RC f78a5e153839 | blender-5.3.0-candidate+v53.f78a5e153839-linux.x86_64-release.tar.xz | 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc |
| Godot 4.7.2.stable.official.ed1daf0bf | Godot_v4.7.2-stable_linux.x86_64.zip | cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4 |

These hashes identify the provided archives; no independent publisher-signature check is claimed. Do not put executables in Git. Use owner-provided or separately verified official binaries, executable paths outside repository and disposable workspaces. Python 3.10+ target, tested CI 3.14.4; Xvfb/Mesa llvmpipe for optional capture. Physical GPU and final Blender 5.3 verification pending. Re-download only from trusted upstream after checking release identity and publisher checksum. See evidence/v0.1.0-migration.

## Runtime availability incident — 2026-12-01

At fca68527ba1fdbcd81836c346c9a5d357145d238, contracts 196 PASS
(46750715389); repaired UV2 and compatibility native jobs rejected the
maintainer mirror before executing Blender (46750715717, 46750715308).
Mirror returned approximately 238.9 KiB, not the 400960200-byte owner archive.
No archive artifacts in queried previous successful runs. Local execution
unavailable this turn; cannot re-hash or transfer the mounted owner archive.

Five active PR #25 native workflows now share acquire_pinned_blender.py.
Reject incorrect size/hash, try the existing official publisher route only
if the publisher checksum identifies the exact original SHA, and fail closed
if neither yields the original bytes. Never accept an alternate build.
Godot gate untouched. Four synthetic acquisition tests added; native and new
contract results NOT_RUN at commit. Older inactive workflows untouched.

Maintainer recovery: restore the exact Blender archive on an authorized
HTTPS direct-download mirror; verify file size 400960200 and the SHA above
from a fresh unauthenticated download if using a public download link.
Set repository Actions variable APEX_BLENDER_PINNED_ARCHIVE_URL to that URL.
Do not embed credentials or tokens in the variable. A web preview link is
not an archive. Do not commit the runtime binary or disable integrity checks.
No release, merge, asset changes or alteration to geometry gates.

## Mirror restored on 2026-12-02

Two local copies of the original Blender RC matched the size and SHA-256
listed above. The repository Actions variable `APEX_BLENDER_PINNED_ARCHIVE_URL`
now points to the Linux binary on the [runtime mirror release](https://github.com/Jugadru/apex-asset-factory/releases/tag/runtime-blender-5.3.0-rc-f78a5e153839).
An independent anonymous HTTPS GET returned 400960200 bytes with
SHA-256 `03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc`.
The release includes the Blender source archive at the exact build commit and
links to the library sources. Godot 4.7.2 still comes from its upstream release.

At `c42296a`, all 15 native jobs for PR #25 passed archive verification on
their second attempt. The [historical compatibility chain](https://github.com/Jugadru/apex-asset-factory/actions/runs/46752348339/attempts/2)
also passed its native checks. The [strict legacy](https://github.com/Jugadru/apex-asset-factory/actions/runs/46752348353/attempts/2),
[authored](https://github.com/Jugadru/apex-asset-factory/actions/runs/46752348446/attempts/2),
[connected UV2](https://github.com/Jugadru/apex-asset-factory/actions/runs/46752348577/attempts/2)
and [repaired UV2](https://github.com/Jugadru/apex-asset-factory/actions/runs/46752348467/attempts/2)
experiments reached their native checks and failed there. The [stacked PR #26
binary audit](https://github.com/Jugadru/apex-asset-factory/actions/runs/46962112315)
passed for all three families at `7a84f85`.
