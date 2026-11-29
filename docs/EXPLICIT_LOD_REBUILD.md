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
