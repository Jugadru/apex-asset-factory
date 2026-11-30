# Recover exact native runtimes

The native gate pins Blender archive SHA-256
`03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc`
and Godot archive SHA-256
`cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4`.
A matching build name or commit hash is not sufficient. Never substitute a
different compressed archive or update the pins merely to make CI pass.

## Direct Linux execution, no Work or GitHub runner

Use a clean checkout of the exact PR commit and the original archives already
downloaded. Install the normal Linux runtime prerequisites (including Xvfb).
Run:

```sh
bash tools/run_pinned_atlas_qa.sh \
  /path/to/blender-5.3.0-candidate+v53.f78a5e153839-linux.x86_64-release.tar.xz \
  /path/to/Godot_v4.7.2-stable_linux.x86_64.zip \
  /tmp/new-apex-native-workspace "$(git rev-parse HEAD)" gt
```

Use a new workspace each time. Start with GT (includes LOD2), then use
`all` for all six source cases. The script validates both exact archive
hashes before extraction, records runtime versions and commit, runs the
original gate and comparative harness, and returns nonzero on failure.
It does not install system packages, use the network, or promote assets.

## Hosted CI with a maintainer-controlled mirror

When the official publisher checksum disagrees with the pin, the default
workflow still fails closed. A maintainer may explicitly configure repository
Actions variable `APEX_BLENDER_PINNED_ARCHIVE_URL` with an HTTPS URL to a
byte-identical copy of the previously validated original Blender archive.
The same hardcoded original SHA-256 must pass before extraction. This route
does not claim that the publisher's current checksum agrees with the mirror.
Do not put secrets or temporary credentials in the URL. Respect license and
source-code distribution obligations if redistributing the binary.

No mirror is configured by this change. No archive is uploaded. The Godot
download and pinned hash remain mandatory. Both native QA paths run only
after successful archive validation. The independent original gate is not
replaced and failures remain failures. A self-hosted runner on a public PR
repository is not recommended.
