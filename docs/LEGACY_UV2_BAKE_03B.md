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
