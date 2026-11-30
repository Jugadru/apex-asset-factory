# Static grid batching experiment
PR #23 contract CI 46532408722 passed 144 tests. The corrected Next-Gen
benchmark remains the baseline. This opt-in prototype batches only explicit
caller-certified immutable, visible, rigid instances of the same single-surface
opaque mesh resource, same layers, no shadows/GI, no material overrides,
no visibility ranges. It preserves original nodes and their transforms and
can restore the original rendering. No automatic selection of vehicle parts.
Do not use on moving parts, live LOD transitions, distinct paints, or racing
simulation until their synchronization and compatibility are separately proven.

A synthetic Godot 4.7.2 fixture checks duplicate and override rejection,
exact image equality, actual draw-call reduction, unchanged primitive counts,
and rollback on a 40-box grid. This is software rendering CI, not physical
GPU or vehicle performance evidence. All authored GLBs, LODs, import profiles
and existing game interfaces are unchanged. The next gate is an eligibility
inventory and paired tests on the private exact-hash Next-Gen packages.

## API correction
CI 46533672941 failed before batching: BoxMesh does not expose
get_blend_shape_count(), which belongs to ArrayMesh. Restrict this prototype
to actual ArrayMesh resources (the class used by imported vehicle meshes).
Generate a synthetic ArrayMesh from BoxMesh arrays before the test; both
rendering modes use exactly that resource. Reject PrimitiveMesh, nonrigid
scale and shadow-enabled instances as negative controls; also reject skin
arrays and native automatic LODs. Do not relax exact image, primitive count,
draw-call improvement or rollback gates. No native performance approval yet.
