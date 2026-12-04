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
