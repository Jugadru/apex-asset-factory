# Experimental connected UV2 charts

This is a diagnostic prototype, not a replacement for the audited triangle atlas.
It compares independent cells with deterministic pairs of adjacent triangles sharing
an original manifold index edge. It unfolds the two triangles on opposite sides
of that edge and checks exact float32 shared endpoints, positive UV areas,
exclusive cell bounds and the existing two-pixel cell margin. Original index
seams are not welded, and no source GLB is modified.

Run on a validated, UV0-repaired source GLB:

```sh
PYTHONPATH=tools python3 -m asset_factory.paired_atlas_experiment /path/to/repaired.glb \
  --source-sha256 EXACT_SHA256 --budget ORIGINAL_TRIANGLE_BUDGET --resolution 2048
```

The report compares chart count, predicted vertex rows, occupied UV fraction,
minimum altitude and subpixel triangle count. A pair saves two split vertex rows,
but this alone cannot guarantee Godot LOD preservation or improve every model.
The pair packing may still waste space or contain subpixel triangles; those
metrics must be measured on all six original cases.

No production atlas generator, native importer, validator, workflow, or acceptance
threshold is replaced by this prototype. The separate experimental exporter below serializes an alternative GLB; it
cannot claim UV2 import, tangent, baking, visual or LOD equivalence.
Native and visual checks remain NOT_RUN and promotion remains BLOCKED.

## Experimental GLB export

```sh
PYTHONPATH=tools python3 -m asset_factory.paired_atlas_export \
  /path/to/repaired.glb /path/to/paired.glb \
  --source-sha256 EXACT_SHA256 --budget ORIGINAL_TRIANGLE_BUDGET \
  --resolution 2048 --pbr-output /path/to/paired-pbr.glb --size 256
```

The exporter re-reads the GLB, compares exact source corners and metadata,
checks that intended shared indices remain shared (and no unrelated vertices
were welded), and verifies the serialized atlas against the deterministic
chart plan. Optional PBR enrichment uses the existing factory. The overlap
claim concerns unique mesh primitives, not repeated instances. Subpixel
triangles remain a reported diagnostic, not an approval. The existing native
audit assumes one triangle per cell; it cannot certify this alternative
without a separately validated pair-aware audit. Do not promote this export.

## Paired native receipt audit

The independent experimental auditor checks native UV0/UV2 receipts against a
verified paired export. It accepts reordered triangles and the Blender V-axis
flip, but requires unique one-to-one matching, exact shared UV endpoints, no
same-side triangles, the existing precision tolerance and cell padding.
Run the existing Blender and Godot PBR fixtures with --uv-atlas and
--uv-audit-output first, then:

```sh
PYTHONPATH=tools python3 -m asset_factory.paired_native_uv_audit \
  repaired.glb paired.glb native-uv.json --source-sha256 SOURCE_SHA \
  --candidate-sha256 PAIRED_SHA --budget ORIGINAL_BUDGET --resolution 2048
```

Add --flip-v for Blender only. A caller-supplied receipt is not proof of
native execution; the calling harness must record its provenance and runtime
hashes. The command exits nonzero for subpixel altitude or invalid UV data.
The original independent-cell native auditor remains untouched.

## Comparative native harness (opt-in)

```sh
PYTHONPATH=tools python3 -m asset_factory.compare_atlas_native \
  --family gt --blender /verified/blender --godot /verified/godot \
  --workspace /tmp/new-gt-comparison
```

Repeat for 2012 and endurance. The harness builds each original case once,
checks reference A/A, compares independent and paired stages against the same
reference, and records failures without suppressing the second architecture.
It preserves the original independent-only CI path and uses the same native
PBR scripts and strict per-layout UV auditors. It compares exact pixels and
PNG hashes, historical LOD counts, UV0 degeneracy, UV2 precision, maps, atlas
occupancy and imported buffer sizes. This is source-case A/B, not individual
render review of each generated LOD. No physical GPU or promotion claim.
The caller must use independently verified exact runtime archives.

## Adaptive UV2 shape regularization (third diagnostic candidate)

The native comparison additionally evaluates an adaptive candidate. It keeps
the original paired charts wherever minimum altitude is at least 1.25 pixels
at the 2048 reference resolution. Otherwise it blends the UV2 chart toward
a regular triangle or two triangles sharing a common edge, in deterministic
increments, retaining the first valid result. Source positions, normals,
UV0 and triangle order remain unchanged. The report records the number of
adjusted charts, maximum blend and maximum edge-stretch anisotropy relative
to the shape-preserving chart. This deliberately trades UV2 angular/metric
distortion for precision; it is not a proof of acceptable baking quality.
No existing candidate or acceptance gate is removed. The native audit verifies
the exact adaptive plan, both UV layers, shared edges and overlap.
