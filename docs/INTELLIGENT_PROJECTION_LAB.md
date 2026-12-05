# Intelligent Projection Lab — reference integration and controlled roadmap

Baseline exact SHA f913c0cb2a17b29394b8070c1f25a19560c537c3; run 47510201120 success all three family jobs. This is a measurement, not vehicle bake approval. 149376 samples, 355 misses, 10 opposite geometric normal hits. 288 misses are rim/alloy (24 per wheel across 3 LOD2 models); GT canopy glass/paint 36 LOD1 and paint 31 LOD2. All missing remain missed at 2% through 10% source local diagonal. Prior all-LOD normal qualification exact 5465ba3 run 47458985051 9/9 PASS. Do not change original geometry, existing historical gates, accepted assets or game runtime.

## Reference inventory / integration policy

Use public documented concepts with independently written implementations. No external code, archive, dependency, trademarked assets or proprietary implementation copied. Dependency adoption requires exact version/license review, reproducible build and comparator, owner-approved promotion.

| Reference | Relevant technique | APEX implementation / gate |
|---|---|---|
| [Adobe match by name](https://experienceleague.adobe.com/en/docs/substance-3d/bakers/features/matching-by-name), [cage settings](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/baking/mesh-map-settings) | isolated piece and bounded cage, frontal/rear range | existing exact component/material matching; new per-piece range diagnostics; adaptive actual cage remains NOT_RUN; no proprietary code |
| [Open3D raycasting](https://www.open3d.org/docs/latest/python_api/open3d.t.geometry.RaycastingScene.html) | ray/closest surface, primitive IDs, barycentric correspondence | native mathutils BVH alternative rays, hit face, barycentric, authored/geometry orientation, ambiguity; no Open3D installed |
| [meshoptimizer](https://github.com/zeux/meshoptimizer/blob/master/src/meshoptimizer.h) | attribute-aware simplification, protected vertices | future isolated candidate preserving UV seams, authored normals, material boundaries, wheel pivots, exact existing native gates; no replacement yet |
| [xatlas](https://github.com/jpcy/xatlas/blob/master/source/xatlas/xatlas.h) | charts, texel density, padding | future fixed 2048 atlas comparator with identical coverage, min altitude, spacing, A/A and native visual gates |
| [UVAtlas](https://github.com/microsoft/UVAtlas) | stretch-based parametrization, MIT archived project | research comparator only, consider maintenance/platform cost |
| [BakeForge](https://github.com/efimco/BakeForge) | GPU texture baker, MIT per public repository | future CPU/GPU comparison, verify precision, devices, backend and license at pinned commit first |
| [Blender](https://github.com/blender/blender) | selected-to-active and AO | existing pinned Blender Cycles CPU, future full projection and AO |
| Godot | native packed tangent calibration | current sidecar diagnostics; future lit PBR and physical GPU acceptance |

## P0-01 implemented: preserve original sample baseline; compare alternatives

For each of six LOD pairs repeat native atlas gates, repeat original bidirectional ray sampling and verify exact original problem counts. For every miss/opposite geometric hit, save source and target identity, target face and barycentric coordinates, position, nearest distance, original source hit when present, source interpolated authored normal, geometric normal comparison, candidate face/barycentric. Compare target face normal and 15/30/45 degree cones (eight azimuths, both directions), plus nearest-point diagnostic. Same named part/material only. Compare fixed 0.5/2/5/10% local ranges. Screen candidates with authored normal dot >= .5; report ambiguous close-distance but materially different positions or normals. These are preregistered experimental candidate-screening thresholds, NOT an angular fidelity or production acceptance tolerance. Nearest is diagnostic only, never automatic substitution. Other-material proximity is evidence only. No automatic candidate selection for baking, no extrapolation, no geometry edits. Exact A/A, counts, original SHA, native gates; record all problematic samples, not just examples. New tests NOT_RUN at commit.

## Incremental next milestones

- P0-02: classify rim radial tessellation vs cap/normal issue, canopy same-material boundary mismatch; compare source authored vs geometric normals for the 10 opposite hits. Use sample evidence to design independent per-part cage; use holdout texel positions and ray directions, test no cross-material bleeding, do not automatically enlarge range or accept nearest.
- P0-03: UV2 texel-level surface correspondence (source face, barycentric, signed distance, frame); verify all interior texels and distinguish missing, ambiguous, material mismatch; use synthetic adversarial overlapping surfaces plus independent source oracle.
- P0-04: compare selected-to-active native cage and analytical transfer for six pairs; original self-bake fallback remains separate and never counts as successful projection. Native sidecar calibration exact, no new negatives, compare source-derived direction and lit PBR across angles/mips. Freeze independent acceptance criteria before benchmarking.
- P1-01: attribute-aware LOD reference comparator on copies; retain original geometry/triangle budgets for accepted assets, compare quality and performance, reject inferior candidates.
- P1-02: atlas comparator with xatlas/UVAtlas methodology; fixed 2048, zero overlap, native tangent/UV/visual and density/margin/occupancy checks.
- P1-03: AO, ORM, mip bleeding, texture compression; verify channel color space, padding, readback, visual error and VRAM. GPU baking comparison only after pinned dependency and physical GPU verification.
- P2: GPU instancing, mesh batching and performance on real fleet; preserve independent mechanical motion, livery, LOD, sporting state; compare real p50/p95, memory and visual fidelity, no synthetic FPS claim.

Every milestone is independent, draft, promotion BLOCKED. Current stage only diagnostic candidates, no qualified recovery or release.
