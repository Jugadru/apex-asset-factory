# Persisted tangents — parallel experiment
Branch from d7246e5; does not interrupt PR #18. The pinned Godot glTF source
ed1daf0bf decodes TANGENT directly, and otherwise generates tangents through
SurfaceTool before committing arrays. Use GLTFDocument + ImporterMesh to
obtain that prepack reference, match exact native corner signatures, and append
float32 VEC4 tangents to the PBR GLBs. No existing binary bytes or JSON fields
(other than new tangent bindings/accessors/views and buffer length) change.
Both the original reference with explicit tangents and the atlas with explicit
tangents must match the original reference pixel-for-pixel and PNG SHA.
Native Blender/Godot tangent and PBR checks and adaptive atlas UV audits apply.
Ambiguous mapping or incompatibility fails closed. This is not a promotion;
LOD3, baking, grid performance and full release remain blocked.

## Expanded native matrix
CI 46296009474 passed 130 contracts and all three GT 512px cases, with
exact pixel and PNG hash identity. CI 46295530687 also demonstrated packed
runtime transfer, but persisted tangents are preferred to runtime mutation.
Extend the existing strict persisted-tangent runner without changing its
mapping/serializer. Run all six historical cases at their historical texture
sizes, plus GT LOD0 and LOD1 at 512px; GT LOD2 at 512px is already historical.
Eight independent configurations in total, split by family across CI jobs.
Record the native Blender/Godot UV metrics, atlas occupancy and distortion,
and verify the corrected artifact hashes after native import checks.
This is an explicit-LOD full-detail visual gate, not a claim to recover the
historical 520 automatic surface LODs or approve default-distance appearance.
Do not merge the stacked drafts or promote any vehicle solely on this matrix.
Main's separately merged wheel component/profile work remains untouched.

## Residual pixels: exact order experiment
Run 46299574693: 133 contracts, all native tangent/UV gates passed, 5/8 exact
visual cases. 2012 LOD0/1 differ by 2/1 pixels (max channels 28/52), endurance
LOD0 by 1 pixel (max channel 81). Do not reduce the exact visual gate.
For failing cases only, locate exact RGBA differences; compare oriented native
triangles by position and UV0, and report exact decoded normal/tangent differences.
Reject ambiguous duplicate oriented faces. Compare original index order to
reference order, preserving winding. No-op controls and intervention each get
fresh independent A/A captures. Use RenderingServer index-region update with
verified raw and decoded readback, all other buffers identical. Runtime ordered
capture is diagnostic evidence only, not persisted GLB approval. No source change
or release. If successful, investigate persistent importer ordering next.

## Persistent native scene candidate
CI 46323322336: 136 contracts pass. All three residual cases reach exact
RGBA and PNG hash equality after index-order restoration (55/55/32 surfaces);
zero native normal/tangent differences. Original standalone GLB gate stays FAIL.
Test a separate Godot-native deliverable: restore order once in a staging
process, save a bundled PackedScene (.scn), then load it in two fresh projects
without any source GLB or reference asset. Verify exact hashes of vertex,
attribute, skin and index buffers, surface formats/counts, material names,
texture image hashes and selected material flags. Capture using the original
camera/light setup, without runtime patch. Exact A/A and original-reference A/B
remain required. Test all eight cases; do not promote or mark portable GLB
equivalence as passed. If save/load does not preserve raw buffers or resource
dependencies, fail closed. Physical GPU, full baking, grid benchmarks, LOD3
and Foundation remain pending.
