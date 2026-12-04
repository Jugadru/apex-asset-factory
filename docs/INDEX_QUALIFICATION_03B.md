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
