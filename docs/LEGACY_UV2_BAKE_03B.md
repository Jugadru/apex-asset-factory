# Legacy UV2 native texture-transfer experiment

Base 661dbf82a4e5681a19c826cef387181745f147bb. Prior exact dabb9a1568a73362e840a74a6ff24991957738ff: 200 contracts, connected/repaired/ordered UV2 native PASS, historical automatic workflow FAIL. The base persistence matrix is in progress. This stacked experimental branch avoids cancelling it.

For all three existing LOD0 candidates, after the connected native and exact visual gates, import the hash-identified GLB in a disposable Blender CPU Cycles process. Pin source textures to UV0, bake to UV2 at 2048. Join only the imported disposable copy; verify triangle count. Bake white coverage (margin zero), albedo, roughness and metallic via emission (margin two pixels). Independent pixel-center raster checks a 0.25 pixel interior band, not a full edge-raster oracle. Reject missing interior coverage, nonfinite data, missing alpha in channel interiors, out-of-unit-range interior samples, missing PNGs or incorrect readback dimensions. Repeat in fresh single-threaded processes and require identical raw pixel and PNG SHA256, receipts and source hash. Record observed coverage and extrema; no arbitrary stretch or visual tolerance calibration. Existing LOD1/2 atlas gates still run but their baking is NOT_RUN. No texture replacement, material rebinding in production, normal projection, AO, emission map or quantitative baked color fidelity claim. Coverage and repeatability alone are not baking homologation. Full PBR baking, persisted atlas, physical GPU and Next-Gen revalidation remain separate. No approved assets changed; new tests NOT_RUN at commit.

## Phase 2: all levels and measured material transfer

At 206b115741c23c4acb35916c2b869ddbfe22b297, run 47391591244, all three LOD0 bakes PASS:
2012 2026000, GT 2355628, endurance 2393822 interior pixels,
zero missing coverage; exact raw and PNG A/A for four channels
per vehicle. PR25 661dbf8 persistence 9/9 PASS, 202 contracts,
7/8 workflows. Legacy automatic regression still FAIL.

New independent workflow runs --bake-all, preserving the original
LOD0 workflow. Nine levels, exact repeat for each four-channel bake.
Then an unshaded Godot diagnostic on the same imported atlas mesh:
two opposing oblique cameras, UV0 reference versus UV2 baked PNGs,
one white foreground mask and albedo/roughness/metallic channels,
base mip linear sampling, both routes opaque and double-sided for
measurement. Original material tint and scalar factors are applied
to reference, baked already includes factors. Reject unsupported
UV transforms or channel mappings. Require exact mask equality and
exact PNG/RGBA A/A in separate processes for both routes. Record
foreground RGB8 MAE/RMSE, changed pixels, p95 and max per-pixel
channel delta. Metrics are MEASURED, not an equivalence PASS:
reference includes the native import texture encoding, view coverage
is finite, mipmapped/lighting/alpha/normal/AO fidelity unqualified.
No new arbitrary acceptance tolerance, no source asset changes, no
normal projection or game integration. New tests NOT_RUN at commit.

## Phase 3: self normal transfer, flat control

Exact 7fbf7827d69ca840c92203d12e80b7073a4a75b4, 47396115380 and 47396115479 PASS.
All nine bakes complete with zero missing interior coverage and exact
raw and PNG repeats. All 54 channel comparisons measured; metallic
18/18 exact, albedo MAE 0.4738–0.9558 RGB8 (max 16), roughness MAE
0.2791–0.3380 RGB8 (max 25). These are base-mip unshaded measurements,
not a new accepted visual error budget.

New optional --normal-lod0 workflow retains the connected atlas and
existing exact visual gates. Import original candidate in disposable
Blender, explicitly bind normal-map source basis to UV0 and bake to
UV2 tangent basis. Compare a no-normal-map flat control and self
normal bake, both 2048 non-color, two-pixel margins. Require independent
coverage, finite unit-range samples, positive decoded lengths, interior
alpha, PNG readback within one 8-bit quantization step, exact repeated
raw/PNG receipts and distinct normal-vs-flat interior hashes. Measure
decoded length and angle from flat, not angular error against source.
This is a diagnostic of self transfer, not proof of correct tangent
basis conversion, projected high/low normal fidelity, AO, material
rebind or full PBR approval. No release; tests NOT_RUN at commit.

## Normal hemisphere incident

At 956b8d6936ad45bf2635a525fdd9ec8be0de1fe7, 47400045544 PASS for transfer/coverage/repeat only.
2012 LOD0 has 20 negative-Z interior pixels, max flat angle 178.4117
degrees. GT and endurance have zero, max angle 4.9208 degrees.
Flat controls all 0.31775 degrees (8-bit quantization). Actual source
angular fidelity remains unqualified; do not call 2012 homologated.

New optional --normal-diagnose leaves the prior native transfer
workflow intact. Reproduce exact same bakes, localize up to 64
negative-Z texels against independent strict 0.25px triangle interior
membership, record barycentric weights, face/corner normal agreement,
UV0/UV2 tangent frames, material and source image. Record missing or
ambiguous ownership instead of assigning silently. Joined diagnostic
mesh IDs are not original object IDs. New independent gate rejects
any interior negative-Z texels, preserving prior results. No pixel
clamping, normal flips or changes to geometry. This is diagnosis,
not a fix; tests NOT_RUN at commit.

## Winding causal experiment

Exact 875742fd117b6bf747b7f49c8032deb805fdad4d, hemisphere workflow 47402658371: GT and
endurance PASS, 2012 LOD0 FAIL. All 20 negative texels have a
unique owner: carbon joined triangles 7121 (3 texels) and 7130
(17 texels), geometric/interpolated normal dot approximately
-0.76863 and -0.16974. Tangents at those samples are orthogonal
within the reported floating-point precision. Correlation is not
proof of source winding as root cause.

New 2012-only --normal-winding experiment keeps source asset bytes
and original hemisphere workflow unchanged. Select only uniquely
localized opposing-face polygons, require every corner normal to
oppose the geometric normal; no hardcoded triangle IDs. Reconstruct
a disposable joined mesh twice, first with identical face order,
then reversing only those faces. Keep vertex positions, per-corner
UV0/UV2, material assignments and requested custom normals; record
actual custom normal reconstruction delta. Require identical atlas
interior mask. Re-bake both controls and record exact hashes and
negative counts. Qualify the causal proxy only if the unchanged
rebuild is byte-identical to the baseline and the reversed proxy
has zero negative-Z interior texels. Otherwise FAIL/INCONCLUSIVE.
Repeat all receipts independently. This is not a production fix,
not proof of global mesh orientation or visual equivalence, and
not permission to alter the original winding. Tests NOT_RUN at commit.

## Index-only causal experiment
Exact 89131d1d29af295ab644be1de2ec7cda5510cd72, run 47411306512: 2012 LOD0
rebuild control retains 20 negative pixels but raw/PNG identity fails;
custom normal reconstruction max delta 0.0003355794. Reversed
proxy has zero negative pixels, max flat angle 4.9207954 degrees,
11804 triangles. INCONCLUSIVE, not a production correction.

New separate --normal-index experiment maps all uniquely identified
defect faces back to the exact candidate GLB using material and
unordered UV2 corners (Blender V flip, 0.001 pixel matching tolerance;
reject any missing/ambiguous match). Swap only two indices per
identified triangle in the existing BIN chunk. Reject aliasing views,
verify every other byte and all active index triangles, keep JSON and
all attributes/textures unchanged. Fresh byte-identical GLB control
and patched candidate each execute two isolated native bakes.
Require exact baseline control receipts, exact coverage and zero
negative-Z pixels for causal PASS. No alteration of approved files.
The original hemisphere and reconstruction experiments remain
unchanged, including their failures. Topological winding consistency,
native visual identity and real production repair remain separate
gates. New unit and native tests NOT_RUN at commit.
