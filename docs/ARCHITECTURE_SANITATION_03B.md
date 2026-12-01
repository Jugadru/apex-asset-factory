# Architecture sanitation phase 1 — candidate 0.3.0.3B

Exact prior head 70edf61ea7d9ec681e2c29716333912e7d918097: contracts 168 PASS (46720153600); native strict FAIL all six (46720153572). Strict Guard 17/464, directed 29/464. Directed fixes 22 stock-invalid targets; remaining 435 targets blocked. Do not select either variant for production. No third UV Guard variant in this phase.

520 provenance: commit 67ec6595fcb4ca8b6522cd683d2d8a9ccda0f2bf added literal per-case counts to native_atlas_qa.py; v0.3.0.2 summary has no automatic surface count. Source of those literal numbers not established by that diff. Keep gate untouched; not a demonstrated historical PASS. Counts represent surface levels, not 520 car assets.

Measure indexed topology before/after repair and actual Blender master immediately before export, using exact generator source and request; stop before the original export call. Compare all 58,000 historical triangles; for each LOD0 only, test Blender native Decimate at ratio .5 on temporary duplicate objects, not an approved model. Record geometry connectivity, material slot loss, component changes, bounds drift and original UV0 zero area. This is a diagnostic comparison, not an exact target or artistic acceptance. For stock Godot targets, F=2V-B-2chi follows Euler and triangular edge incidence. With invariant boundary edges B, Euler chi and at least K protected rows, F >= 2K-B-2chi, and interior edge collapses remove two faces. Classify every target; NOT_RULED_OUT is not reachable proof. Reject invalid indexed topology. Retain all old strict gates and UV Guard reports.

Roadmap: native master topology and feasibility -> compare actual procedural full 3-level chains and pre-export chart-aware decimation with UV0/UV2, material baking and silhouette/error metrics -> deterministic serialized tangents -> independent GLBs and explicit LOD selection with calibrated distance/error -> complete Godot verification, exact A/A & matched-level A/B -> Foundation compatibility. Existing Next-Gen #22/#24 authored path preferred; recover four exact private packages before 16-level fresh validation. Their absence locally remains blocker. No private package reconstruction from receipt.

Pinned Godot vendored meshoptimizer.h at ed1daf0bf blob da6acf06e173bdb6a8d666324ea3cc93c8f31df2, version 1.1 (1010), exposes meshopt_simplifyWithAttributes, Lock/Protect, and experimental SimplifyPermissive. Candidate for isolated native comparator; no third-party download, build, source engine patch or claim of meshoptimizer native test yet. Attribute error is not hard UV nondegeneracy. Preserve original topology/UV/material gates. Existing procedural LOD functionality in lod.py and lod_policy.py unchanged. Do not alter the Foundation or game. Full-chain comparison, UV2, global overlap, visual equivalence, physical GPU and promotion NOT_RUN/BLOCKED. New CI required.

## Phase 1 measured — CI 46723304185, df9f4c460a6738751696aea3516b5d7422ac6cae
172 contracts PASS (46723304265); all six strict native cases FAIL.
All 58,000 master/original/repaired triangles agree; native master
indexed boundary edges are zero for all six. The serialized topology
has many duplicated and protected rows. 431/464 current targets fall
below the exact protected-row floor; 33 are NOT_RULED_OUT, not PASS.
The six below-floor counts are 89/61/41/97/46/97. Of 261 stock-invalid
targets, 239 are below the floor. The half-ratio native Blender tests
yield 5902/7540/7558 triangles for 2012/GT/endurance LOD0, respectively;
UV0 zero-area counts 18/92/97. 154 objects changed local bounds;
no measured component or material index count changes in those
copies. No selection of generic decimate. Historical strict gates
untouched. The Hybrid experiment commit 3cf1100308e524697bc4ad178899e5e4d3c68024
is preserved on experiment/uv-guard-hybrid-03b, not merged here.

## Phase 2A — procedural master chain comparator
Read the exact existing generators and requests at LOD0/1/2, stopping
before export in isolated Blender processes. Reuse phase 1 LOD0 master
and build LOD1/2 fresh for each family, including the previously absent
GT LOD1 and endurance LOD1/2. Record per-object names, exact world
transforms, material slot names/used indices, connectivity counts,
world envelopes, maximum object bound deltas, per-object triangle
increases, total monotonicity and raw UV0 defects. No new geometry
algorithm, exporter, asset, or promotion change. Record all differences
rather than hide them. Diagnostic NOT_RUN at commit; native comparison
of exported PBR/UV2/tangents and calibrated surface error still pending.
Local environment returned ClientError. Hosted CI is distinct evidence.
