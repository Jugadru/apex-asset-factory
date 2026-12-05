# Corrected winding native qualification (stacked experiment)
Base 6b9ff5f83e1aa23129b587992e3a7b46d40c44d6, run 47421012534 job 145349227321 PASS: 20 to zero negative-Z texels, exact unchanged control and coverage, exact repeated candidate normal bake. Source 524a16e269edca7a800544d90fdc3e9381bbe1d517a3a96babc0a1d8f786aa5d; candidate 5845a95bb1fd9f4db00edb7dec5736b4b9b631c2a299278a7f645078e2b686bf. Swaps mesh46 primitive0 triangles113/122, accessor234, four-byte windows. Prior reconstruction and hemisphere experiments remain FAIL. Existing PR27 fidelity run still active: stacked branch avoids cancellation.

Reproduce causal gate, then audit the exact candidate in a fresh native project. Compare unordered geometric faces, exact-position undirected edge incidence within mesh, new two-face orientation conflicts and changed nonmanifold orientation. Require no new conflicts or changed nonmanifold orientation; existing defects are recorded, not silently declared absent. Native Blender/Godot PBR, UV0/UV2, tangent gates and exact mesh receipt. Existing historical camera, opposing and high-side views, exact PNG/RGBA controls A/A and A/B. Preserve exact historical reference. No alteration to source GLB or previously qualified atlas, no acceptance tolerance adjustment. Topology audit is not proof of global watertightness, and visual captures use original UV0 PBR maps, not baked normal rebinding. Persisted corrected scene, normal angular fidelity, baked runtime, physical GPU and production release remain blocked. New tests NOT_RUN at commit.

## Bake-only proxy, not a geometry fix

Exact e22aec727615058e0c51bc21ea8bef1228da2780, run 47422112451 job 145353044610: FAIL topology.
Index-flipped candidate creates six new two-face orientation conflicts
in closed mesh46 (354 exact-position edges, zero boundary and nonmanifold
edges), whereas original mesh46 has zero conflicts. Both native UV gates
and mesh receipt pass, all 11 exact visual comparisons pass. Candidate
geometry is rejected for runtime; do not waive the failed topology gate.

New --normal-proxy route reproduces causal index experiment solely for
offline texture creation; retains the original source GLB with original
topology. Independently read baseline and proxy PNGs, require zero
negative interior texels and zero changed interior pixels outside the
affected face interiors. Record changes outside interior (including
padding) without claiming margin equivalence. For all localized
original defects, estimate normal direction from the source normal
image at barycentric UV0 (bilinear repeat, base mip), interpolated
orthonormal original UV0 and UV2 tangent frames, and require improved
angular error versus baseline. Record actual angular errors rather
than setting a post-hoc tolerance. Exact repeated diagnostic and
input hashes. This is limited analytical evidence, not runtime normal
fidelity or approval of proxy mesh. No source or texture pixel
modification by the auditor. Original failed qualification remains.
New tests NOT_RUN at commit.

## Original geometry native normal runtime diagnostic

Exact faa87b0fb2f8ffae56a1e4a3ff22bef754772699, 47431667784 job 145386252630 PASS:
20/20 defective texels improved, zero negative after, zero changed
unaffected interior, 158 changed outside interior, 2026000 interior
pixels, maximum estimated proxy angular error 4.16335 degrees versus
minimum original 179.39672. Original GLB unchanged; repeat PASS.
Geometry winding qualification 47431667618 still FAIL and is not waived.

New --normal-runtime workflow repeats proxy gate then creates a fresh
Godot project containing ONLY the original GLB. Compare source UV0
normal map with both original and proxy baked UV2 PNGs in three views.
Generate UV2 tangents through a disposable SurfaceTool input with UV2
as UV0, reject any native position, normal, UV or index remap before
copying tangents, then verify exact readback of all non-tangent arrays.
Replacement mesh is in memory only, never exported, no proxy indices.
Require exact A/A for each route, exact foreground masks and flat
normal controls. Record RGB8 normal-direction metrics for base mip and
implicit mip sampling. Baked images generate normalized mipmaps; shader
reconstructs positive Z from sampled XY as an explicit diagnostic
convention, not a production lighting implementation. No post-hoc
fidelity tolerance or claim of angular equivalence; no release.
New native and unit tests NOT_RUN at commit.

## Native runtime log-path correction

Exact 35f2e05c3774e76a9774674216a3116099a993e4, run 47432810386 job 145390200686 FAIL before graphical capture: secure_run requires each new log directly inside its execution workspace. Import completed; capture caller passed the parent directory for the log while using the project subdirectory as work. Move only the capture log path into the project directory. Keep the bounded executor and all validation criteria unchanged. Proxy workflow 47432810268 PASS; winding geometry workflow 47432810261 FAIL as expected from topology. Native runtime fidelity remains NOT_RUN; new revision untested at commit.

## Direct native tangent generation correction

Exact 7e1311cb2aa47b8610f08141985b31b230681626, run 47435398547 job 145399149583 FAIL:
reference route reached graphical capture; baseline route exited 9
with "UV2 tangent generation reordered or changed native geometry".
Log path correction worked. Prior implementation passed arrays through
an additional temporary ArrayMesh and SurfaceTool.create_from; the
precise changed slot was not logged, so extra packing is a hypothesis,
not proven cause. New route passes native decoded positions, normals,
UV2 and original indices directly into SurfaceTool.begin/add_vertex/
add_index/generate_tangents. Compare each resulting input array exactly
before extracting tangents. Log slot and size for mismatch. Keep the
existing strict replacement readback, A/A, flat and mask gates.
No topology, UV or normal mutation in source; no relaxation of gate.
New revision NOT_RUN at commit. Runtime diagnostic remains blocked.
Proxy workflow 47435398587 PASS; rejected winding workflow still FAIL.

## Deep investigation: immutable geometry sidecar

Exact a757d9dc8b9aa0941a36be120bcbfbde063b13cd, 47447845117 job 145441744773 FAIL exit 10:
direct SurfaceTool generation passed input comparison; ArrayMesh
replacement readback drift at slot 1 (NORMAL). No evidence of position
or topology change. Source inspection of pinned Godot ed1daf0bf
(scene/resources/surface_tool.cpp, servers/rendering/rendering_server.cpp,
drivers/gles3/shaders/scene.glsl) confirms octahedral 16-bit normal
encoding/decoding even in the non-attribute-compression route, and
MikkTSpace callback writes per-corner results back through existing
indices. The reference MikkTSpace header explicitly cautions against
overwriting shared indexed tangent frames. Engine Compatibility normal
shader reconstructs Z from XY and uses interpolated unnormalized TBN;
RGB negative-Z defects need separate measurements.

New --normal-sidecar is an additional experiment, not a waiver of
the failing ArrayMesh replacement route. Generate UV2 tangent frames
on unindexed face-corner input and require exact input identity. Map
back to existing vertices ONLY when every corner sharing a vertex
has identical frame and sign; otherwise fail without averaging or
splitting. Store frames in per-surface RGBAF texture and read with
VERTEX_ID in vertex shader. Never rebuild the original mesh. Require
exact CPU image data readback, before/after native raw buffers and
all arrays, exact A/A, mask and flat normals. UV0 sidecar calibration
uses original native tangent data and must match native direction
capture exactly; any difference blocks the diagnostic. Compare
normal directions for both RG-positive-Z and signed RGB (baked only)
at base mip and implicit mip in three views. Source reference uses
Godot RG decoding, not an uncompressed RGB reference. No runtime
PBR/material fidelity tolerance, performance or release claim.
New tests NOT_RUN at commit; physical GPU, signed-RGB mip validation,
all-LOD coverage, projection, AO, historical regressions outstanding.

Sources:
https://github.com/godotengine/godot/blob/ed1daf0bf/scene/resources/surface_tool.cpp
https://github.com/godotengine/godot/blob/ed1daf0bf/servers/rendering/rendering_server.cpp
https://github.com/godotengine/godot/blob/ed1daf0bf/drivers/gles3/shaders/scene.glsl
https://github.com/mmikk/MikkTSpace/blob/master/mikktspace.h
https://docs.godotengine.org/en/4.4/tutorials/shaders/shader_reference/spatial_shader.html

## All-LOD immutable normal transfer

Exact a62d74f92aacc4842ad94574ccdd6fbde7efd264, run 47448648931 job 145444475149 PASS.
2012 LOD0: original buffers unchanged, 11804 triangles, 71 surfaces
with UV2 tangent sidecar, exact A/A, exact masks and flat normals,
12/12 exact UV0 calibration comparisons. Proxy RG/RGB directional
diagnostic MAE 0.40049–0.53593 RGB8 per channel, maximum 11 RGB8,
p95 max-channel 1–2. This is not angular or lit PBR equivalence.
Proxy run 47448648841 PASS; prior geometry-changing experiments
47448648834 and 47448648938 FAIL and remain unchanged.

New independent --normal-all workflow covers three families, each
LOD0–LOD2, requiring all nine cases. Every case repeats the self bake
with coverage, exact A/A and strict hemisphere diagnosis. A clean map
is selected directly only if zero negatives and matching provenance,
coverage and receipt; sidecar runs both identical-map routes and
requires exact output equality. A defective map must pass index-only
causal proof and analytical proxy gate before native sidecar
measurement. No geometry repair is applied to the runtime GLB.
Preserve all original native structural and visual gates, no altered
thresholds. Existing LOD0 workflows unchanged apart from the shared
sidecar selector accepting the verified clean route. Three family
jobs in parallel, 60-minute bounded CI job limit, existing subprocess
limits unchanged. New tests NOT_RUN at commit. A/A calibration and
normal-direction measurement do not certify full lit PBR, AO,
projection, physical GPU performance or release readiness.

## Packed tangent calibration and failure receipts

Exact a5189fdf847d05a5a504d1c0c2db75244bba6a23, run 47453092241: 7/9 PASS, 2012
job 145459607740 all levels PASS, 50 negative interior texels
(20/17/13) corrected to zero, original geometry unchanged.
GT job 145459608704 LOD1 FAIL and endurance job 145459607341
LOD0 FAIL: exact UV0 sidecar calibration. All four other GT/endurance
levels pass. Prior exception did not retain calibration metrics.

Pinned Compatibility shader decodes the original octahedral
UNORM16 tangent directly on GPU and normalizes the signed cross
product for its bitangent. Previous sidecar calibration used CPU
decoded tangents and omitted the initial bitangent normalization.
This is a concrete implementation difference, not yet proven
causal for these two failures. New calibration reads the native
packed tangent using RenderingServer format offset/stride, rejects
compressed axis-angle and unsupported layouts, copies normalized
encoded values into RGBAF sidecar, decodes on GPU and normalizes
the bitangent before model/view transform. All cases use this same
route; no tolerance added. Preserve former CPU-decoded calibration
as an independent repeated diagnostic route. UV2 generation and
bake path unchanged. Log histogram, count, maximum, bounded pixel
coordinates and RGB values for both calibration routes before
enforcing exact packed calibration; retain the receipt even on
failure. Exact A/A, geometry, mask, flat, and clean identical-map
controls remain. No promotion, new tests NOT_RUN.
Sources: pinned Godot drivers/gles3/shaders/scene.glsl,
servers/rendering/rendering_server.cpp (format offset/stride and
native octahedral normal/tangent arrays).

## All-LOD normal gate verified, projection calibration begins

Exact 5465ba313c377fb37b3b0d86f58d3671f9351189, run 47458985051 PASS all three
jobs 145479517692 (2012),145479518172 (endurance),145479518190 (gt).
9/9 all-level diagnostics pass; 108/108 packed UV0 calibration
comparisons exact; 50 corrected negative interior texels (20/17/13).
Original CPU-decoded route reproduces single pixel red-channel drift
at endurance LOD0 (340,238: 178 vs 177) and GT LOD1 (376,384:
220 vs 221), each in four direction modes at the same view. Packed
route exact. 8 unit tests per job PASS. Geometry immutable; native
direction diagnostic remains distinct from lit PBR equivalence.
Historical winding/mesh-repack failed experiments preserved.

First projection milestone is a standalone analytic fixture using
the exact pinned Blender CPU Cycles. 128-triangle planar source and
2-triangle target, flat and positive/negative 0.25 slopes, projected
via selected-to-active with explicit ray range. 512x512 target UV,
independent interior mask, white emission projection coverage and
a deliberately partial source as negative control. Exact A/A PNG
and raw receipts, geometry fingerprints unchanged. Expected normal
(-slope,0,1) normalized; fixed pre-test angular gate 0.5 degrees
based on RGB8 rounding (not a vehicle material fidelity threshold).
No production asset modified. Real LOD0-to-LOD1/2 projection,
source-part correspondence, cage tuning, Godot lighting, and
historical regression gates remain pending. New tests NOT_RUN.

## Vehicle projection correspondence preflight

Exact 26e1356f50fe6a0dadab8309709f9bbc746417bf, run 47504278393 job 145624940149 PASS:
three full 147456-pixel analytic fixtures with zero missing interior,
zero negative Z, exact repeated PNG and raw receipts. Maximum errors
flat 0.317751853 deg, positive 0.278668663 deg, negative 0.279051575 deg.
Partial negative control 73728/147456 missed as expected. Three unit
tests PASS. All-LOD normal transfer rerun 47504278365 success.
The fixture does not establish real vehicle projection quality.

New --projection-preflight uses the three already-native-qualified
connected atlas GLBs per family and pairs LOD0 against LOD1 and LOD2.
Validate exact named component/material membership, transforms and
hierarchy independent of mesh order. Combine primitives only within
the same component and material. Blender mathutils BVH on exact GLB
local positions; sample four barycentric points per target triangle,
use interpolated authored target normal and both ray directions,
separately count coincident hits, misses, opposite geometric normals,
and two-direction hits. Normalize distances by source part local
bounding diagonal; fixed diagnostic ranges .005/.02/.05/.1, nearest
distance also reported. Not a production cage size recommendation:
no texel-level coverage, full world-space distance, source material
normal texture, or actual vehicle bake measured. No arbitrary
cross-part hits or nearest-surface substitution. Exact repeated
receipts and original hashes, prior native atlas/visual gates remain.
MEASURED is not PASS for projected normal fidelity. Six pair
diagnostics requested; no release, no merge, new tests NOT_RUN.

## Projection preflight execution failure

Exact f31b24d18ce4eb647487d7b8908488724efce3d9, run 47505600022 FAIL in all three family jobs
(145629040643, 145629040839, 145629040854). All nine native atlas
levels and three Python correspondence tests per job PASS. First
LOD0-to-LOD1 Blender subprocess exits 1 before receipt; old caller
did not emit the native traceback. All-LOD normal run 47505599920
and analytic projection 47505600296 PASS. Root cause not yet proven.
Static review found the Godot-style Vector.is_finite() call in
Blender mathutils code; replace with math.isfinite per component.
Add actual native BVH coincident and nonzero ray-hit controls and
require their receipt. Emit bounded native log tail (up to 16 KiB)
with source/target hashes on subprocess failure. No changes to
pairing, range, geometry or acceptance criteria. New tests NOT_RUN
at commit. No vehicle projection result or promotion claimed.
