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

## Native proof and vehicle inventory
CI 46533966138 passed: 144 contracts, native Godot 4.7.2 on llvmpipe,
40 -> 1 draw calls with 480 primitives unchanged, exact RGBA equality
and rollback 40 draw calls. This is a synthetic box grid only.

The next read-only inventory shares the same resource/instance predicates.
It excludes mechanical and livery/DRS paths, counts resource-sharing groups,
and does not disable shadows or GI to force eligibility. Technical candidates
are not certified static. Run on extracted private manifest-locked packages:
```sh
PYTHONPATH=tools python3 next_gen/vehicle_batch_inventory.py /path/to/packages /new/external/workspace /path/to/Godot
```
The runner stages byte-identical GLBs through integrate.py, imports them with
the homologated profile and inventories 40 copies of each of the 12 LODs,
then rechecks their hashes. No GLBs need to be published. No draw-call benefit
is inferred from theoretical group counts, and no assets are mutated.
The synthetic fixture now checks inventory accounting and protected path
exclusions. The private package run remains NOT_RUN until exact inputs are
available to a trusted runtime.

## Shadow-compatible experimental path
CI 46534621109 passed the 144 contracts and static native fixture, including
inventory exclusions. The default batch policy still rejects all shadow casters.
Add a separate opt-in for identical normal shadow-casting settings (ON only;
no mixed modes, double-sided or shadows-only). Preserve the flag on MultiMesh.
The inventory default is intentionally unchanged pending native proof.
New synthetic fixture uses lit opaque StandardMaterial3D boxes, ground and
directional shadows. Shadow-off negative control must change pixels, and
restoring it must reproduce the baseline. A/A, exact RGBA A/B, primitive count,
draw-call reduction and rollback are mandatory. No change to the 12 authored
GLBs, materials, controller, catalog or version. Private vehicle package bytes
are not available through the current GitHub connector; real inventory and
physical GPU benchmark remain NOT_RUN. Do not interpret synthetic tests as
vehicle performance or enable the experimental flag in the game.

## Shadow fixture compile correction
Run 46538027197: static box test PASS (40 -> 1 calls, 480 primitives, exact image),
144 Python contracts PASS (46538027042). Shadow fixture failed to parse because
GDScript cannot infer the type of passed from dictionary values. Explicitly
convert counters to int and declare the gate bool; retain every visual,
shadow-control, primitive-count, draw-call and rollback requirement. Shadow
rendering remains NOT_RUN until the corrected fixture executes.

## Multi-surface batching
CI 46539465013 native PASS: static 40 -> 1 calls (480 primitives),
lit shadow fixture 81 -> 3 calls (962 primitives), zero differing pixels,
shadow negative control and rollback PASS; 144 contracts PASS in
46539464991. All results are llvmpipe, not physical GPU.

Add an independent explicit opt-in allow_multi_surface, default false.
Reuse the identical authored ArrayMesh for all instances; no surface merge,
vertex re-encoding, material collapse or atlas change. Every surface must be
opaque, triangle-based, unskinned, without automatic LODs or next passes.
Reject material overrides on every surface. The new fixture uses 40 instances
of a two-surface mesh with visibly distinct PBR materials and active shadows.
Require default/shadow-only policy rejection, second-surface override and
transparency rejection, mixed shadow rejection, stable A/A, positive
shadow and second-material visibility controls, exact A/B, identical
primitive counts, draw-call improvement and complete rollback.
The original static and shadow fixtures remain unchanged and rerun.
Inventory remains on the original conservative default until this passes.
No real vehicle measurements, no version change or publication.

## Dynamic batching 1.0 (experimental)
CI 46540677308 PASS: static 40 -> 1 (480 primitives), shadow 81 -> 3
(962), multi-surface 161 -> 5 (1922); all exact pixels, rollback and
material/shadow controls PASS on llvmpipe. Contracts 144 PASS in 46540677318.

Add a separate explicit transform synchronization adapter. Sources stay
authoritative Node3D leaves; caller moves them and synchronously calls
sync_transforms before rendering. Validate all source nodes, resource,
layers, shadow mode, transforms and batch root before updating any instance.
Recompute the aggregate AABB on each update. On incompatible source, hide
and discard the batch and restore original visibility. The caller must own
source visibility and lifecycle while active; no automatic visibility/LOD
switching, material changes, gameplay logic or physics interpolation.
This prototype does full per-instance transform writes and resource checks;
CPU cost and GPU throughput are not established.

Native fixture uses six distinct translated/rotated poses, 40 synthetic
two-surface PBR objects with shadows, stable A/A for each reference and
candidate, exact pixel A/B, unchanged primitive counts, reduced draw calls,
per-instance transforms and bounds, and invalid-scale fallback. No real
vehicle assets or game files changed. This is not continuous animation
or a physical GPU benchmark. Promotion remains blocked.

## Dynamic LOD group transaction (experimental)
CI 46541407837 PASS: all six dynamic poses 161 -> 5 calls, 1922
primitives unchanged, exact RGBA and invalid-scale rollback; 144 contracts
PASS (46541408004). All software-rendered synthetic results.

The new adapter groups caller-certified active leaves by exact mesh identity,
layers and shadow mode. It restores originals before the caller switches
LOD, then binds the new active leaves in the same frame. No merging,
re-encoding, LOD edits or automatic visibility changes beyond source
leaves. Singleton/incompatible groups stay individual; duplicate inputs
fail before mutation. Sync failure releases every group. This first
transaction rebuilds groups on each rebind; no CPU-cost claim.

Fixture uses the existing explicit controller (thresholds 18/30/45,
hysteresis 2), 40 synthetic moving cars, four distinct tessellated two-surface
meshes, five mixed states including hysteresis hold, downgrade and return
to LOD0. Require exact A/A and A/B, equal primitive counts per state,
fewer draw calls, correct active visibility, complete rollback and
singleton/duplicate controls. Distances are synthetic inputs, not camera
distance measurements. No vehicle package, gameplay or version change.

## Stable LOD membership reuse
Native CI 46542196049 PASS: five mixed LOD states, 161 -> 5 calls for
all LOD0 (30722 primitives), 161 -> 17 for mixed levels (14402),
zero differing pixels in every state, rollback/singleton controls PASS.
All earlier native fixtures passed and 144 contracts passed (46542196056).

New sync_stable validates the exact active membership, including individual
sources, and reuses existing MultiMesh nodes when membership is unchanged.
Caller must still release before actually switching LOD. A changed or
duplicate membership rejects and releases; no silent partial rebind.
The original fixture remains unchanged and reruns. New fixture reproduces
all five states, checks group instance IDs on the hysteresis hold, counts
four builds/one reuse, checks exact visual and primitive parity and
membership failure rollback. Twelve alternating paired CPU submission
measurements compare stable sync against release/bind/sync for the same
40-part membership. Report raw times and medians, not an FPS claim or
a guaranteed speedup. Physical GPU and real packages remain NOT_RUN.
No asset or version change.

## Bulk transform upload (experimental)
CI 46547051631 PASS: stable membership reuse retained exact images,
primitives and draw calls; 12 samples per mode, medians 1241.5 us
release/bind/sync and 328 us stable sync. 144 contracts PASS
(46547051614). CPU submission only, not FPS.

New optional use_bulk flag packs the complete 3D transform-only buffer
and submits it once, instead of one setter per instance. Default remains
the approved individual setter path. Validate all sources and layout
before touching the buffer. Reject color/custom data and non-3D layouts;
no skipped resource or instance checks. Keep aggregate AABB and rollback.
Fixture exercises six poses including rotations about three axes, compares
float32 buffer bytes against individual setters after an intervening
different pose, and retains exact native A/A, A/B, primitive count and
draw-call reduction gates. Compare 16 alternating CPU submissions per
mode, including validation/packing, excluding pose generation/rendering.
Report medians and samples; speedup is not assumed and an unsuccessful
performance result does not justify default adoption. All prior fixtures
rerun. Real packages and physical GPU tests remain NOT_RUN; no version
or asset change.

## Bulk decision and real-package inventory readiness
CI 46548501091 PASS: exact float32 bytes, six poses, zero pixel differences
and fallback. 16 paired CPU submission samples: individual median 151.5 us,
bulk 175.5 us (+15.84% time); retain individual default. Stable reuse
332.5 us vs rebuild 1628 us on same run (separate fixture). Contracts
144 PASS (46548500950). No FPS or physical GPU inference.

Fix real inventory runner log paths: secure_run requires log.parent==work,
so use the staged logs directory as cwd and absolute project path. Headless
import remains the existing pipeline; inventory itself requires a graphical
GL backend, since raw mesh inspection must not rely on dummy rendering.
Run from X11 or via xvfb-run (software GL accepted for inventory, not GPU
benchmark). Inventory compares strict, shadow-compatible and multi-surface
profiles without modifying GI, materials or geometry. Groups account for
shadow mode and surface count; protect historical GT BodyShell even when
legacy contract omits paint_nodes, reject non-leaves, inspect every surface
override. Extended synthetic fixture asserts counts and exclusions; native
runner parse-only check and Python syntax check added. Actual 12-package
inventory still NOT_RUN, private bytes unavailable. No game promotion.

## Four-family inventory handoff
CI 46549082296 passed expanded synthetic inventory and runner parse check;
144 contracts passed (46549082331). Bulk again slower (169 vs 147 us).
Main d130b0c608685f2709eb63313b540abca097a4f4 includes homologated E04
(PR24), while PR25 staging candidate 3effb518a954e9f30ea9a66c98f982586027fc8b
passed 151 contracts in 46547968096. Neither receipt proves new batching
on real assets.

Keep branches separate. The optional --staging-checkout points at a clean
detached checkout of that exact PR25 revision, used only for staging into
a fresh external workspace. Without it, the legacy three-family path is
retained. Independently freeze all four approved manifest and 16 GLB hashes
in batch-fleet-lock.json, preflight them before allocating the workspace,
and validate the resulting bridge receipts against the same lock. No model,
version or importer modification. No binary package download or upload.

```sh
# Run from trusted PR23 checkout; private archives already extracted locally.
git worktree add --detach /tmp/apex-stage-03b 3effb518a954e9f30ea9a66c98f982586027fc8b
PYTHONPATH=tools python3 next_gen/vehicle_batch_inventory.py /path/to/packages /new/external/workspace /path/to/Godot --staging-checkout /tmp/apex-stage-03b
```

A successful inventory is read-only technical eligibility, not certified
static membership or a performance benchmark. Real fleet inventory remains
NOT_RUN until the private bytes and graphical Godot runtime are available.

## Real vehicle performance lab (execution pending)
CI 46551282425 and 46551282695 passed native fixtures and 147 contracts.
Add a separate diagnostic runner for the four-family staged workspace.
It compares 1/10/20/30/40 cars, 3 repetitions per count and mode (120
process runs). Both modes load identical authored scenes, use the same
camera, wheel/steering/suspension/DRS poses, two roof colors and explicit
LOD checkpoints. Protected components remain individual, no GI or material
policy is relaxed. Candidate selection is diagnostic only, not owner
certification. Strict A/A and exact raw image SHA, checkpoint and moving
primitive counts, rollback and source hashes are required. Measure 150
moving frames after 60 warmup, frame wall p50/p95, draw calls, CPU sync
and renderer-reported memory. No direct GPU utilization measurement;
software renderer results cannot establish physical GPU throughput.
No mixed-family track or game result. Zero eligible groups or worse
timings are recorded rather than treated as improvement.

```sh
PYTHONPATH=tools python3 next_gen/vehicle_performance_lab.py /path/to/staged-inventory /new/benchmark-output /path/to/Godot
```

The native CI only checks script syntax/dependencies; Python tests check
report rejection. The private real-vehicle run remains NOT_RUN. No merge
or version change.
