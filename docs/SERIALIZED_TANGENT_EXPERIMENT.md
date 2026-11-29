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
