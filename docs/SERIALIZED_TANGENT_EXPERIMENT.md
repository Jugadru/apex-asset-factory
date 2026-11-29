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
