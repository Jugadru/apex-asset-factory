# APEX LOD REBUILD 1.0 — phase 01
Experimental stacked branch off the adaptive UV2 revision. PR 17 and the historical
520-surface-LOD gate remain unchanged. No release or replacement of assets.

The proposed explicit bundle has four individually authored GLBs, lod0.glb through
lod3.glb. The first contract verifies source-level untextured indexed GLBs with UV2,
pinned per-file SHA-256, strictly decreasing triangle counts within declared budgets,
and identical local wheel transforms. This does NOT validate textured GLBs, global
wheel transforms, UV overlap, tangents, baking, silhouette, or actual performance.
Those remain mandatory subsequent gates. Never promote a STRUCTURAL_PASS receipt.

Manifest schema 1: vehicle_id, license ORIGINAL, thresholds_m [25,70,140],
hysteresis_m 3, levels (four objects with level, file, sha256, triangle_budget).
Distance values are provisional engineering defaults: the first two match the
existing policy, the third is a new hypothesis. Runtime keeps exactly one visual
child active by visibility; no automatic mesh simplifier is required for the switch.
The controller currently accepts distance from its caller, not screen-space metrics.
Collision, simulation, wheel animation bindings and asset loading remain separate.
The native fixture uses synthetic BoxMesh nodes only; it does not certify a car.
Next: actual GT bundle, world pivots and material interfaces, verify all four
native imports, bake distortion and visual comparisons, grid benchmarks, Foundation
handoff. No missing LOD may be represented by an alias or duplicated file.

## Phase 02 — real GT partial bundle
Build the existing original GT at LOD0, LOD1 and LOD2 independently with the
pinned engines, enrich PBR with adaptive UV2, keep per-level native UV and
tangent gates, compare exact full-detail A/A and A/B. Import the three PBR GLBs
into a new combined project with automatic LOD generation explicitly disabled.
Verify native triangle counts, common world wheel transforms relative to the
vehicle controller, material names and texture presence, UV0 and UV2 altitude,
and tangents. A missing fourth level must be rejected by the real controller.
The visual gate remains separate and strict; differences are not excused by
a successful diagnostic job. PARTIAL_NATIVE_PASS is only a three-level import
experiment. No LOD3 is fabricated. No complete bundle, baking, performance
or release approval is possible yet.

## Phase 03 — visual cause isolation
The previous real GT experiment passed import for 15080/8168/4904 triangles,
but full-detail A/B differed by 1271/1268/1270 pixels respectively. Before
creating LOD3, compare a two-by-three matrix: original indexed source, split
atlas geometry without its UV2 binding, and full atlas, each with and without
normal texture binding. Only JSON references are changed in diagnostic copies;
binary geometry, UV0, index data and image payloads remain byte-identical to
each parent. Every new variant gets an independent A/A check. A missing or
unstable diagnostic is an experiment failure. Normal removal may also affect
importer tangent generation, so the result is evidence of sensitivity, not proof
of one internal renderer mechanism. Full-detail A/B remains an exact release gate.

## Phase 04 — native tangent transplant
The isolation matrix returned exact equality for split vs atlas and for
reference vs atlas with normal binding removed, across all three GT levels.
Test the hypothesis that tangent reconstruction causes the remaining delta.
Match native triangles by exact position, normal and UV0 corner data within
each corresponding mesh surface; reject mismatches, conflicting tangents and
ambiguous duplicate faces. Copy the native reference tangent and sign to
each candidate vertex, preserve all non-tangent arrays and PBR materials.
Rebuild-only controls for reference and candidate separate ArrayMesh rebuild
effects from the tangent intervention. Each capture has an independent A/A.
This is a native runtime experiment, not a serialized tangent export or
a release fix. The original visual gate remains strict.

## Phase 05 — packed tangent recovery
Run 46293346978 passed 127 contracts but failed the reference rebuild control
on all three GT levels: reconstructing ArrayMesh changed a non-tangent array
before the transfer could be attempted. Replace that experimental operation
with a raw RenderingServer vertex-buffer update. Require the uncompressed
attribute format, separate four-byte tangent words, exact offset/stride bounds,
exact readback of the intended vertex buffer, unchanged other surface fields
and unchanged all decoded non-tangent arrays. Reference and candidate controls
write back the same bytes. The transplanted tangent must decode identically to
the original reference. No source GLB is changed. All earlier gates stay intact.
The previous reconstruction result remains in the earlier CI receipt; this
new experiment does not retroactively approve it.
