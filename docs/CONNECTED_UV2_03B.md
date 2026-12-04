# Connected UV2 phase — candidate 0.3.0.3B

Confirmed exact head 90e7497cf909e717504f674e6f32f429b4d198d7: contracts 189 PASS (46739991456); compatibility native 9/9 PASS, 54/54 exact PNG/RGBA and 33/33 switches (46739991414). Old authored and strict automatic gates remain unchanged, not homologated.

New experimental connected atlas route uses original repaired GLB corner arrays, a disposable Blender proxy mesh with exact positional welding inside each material primitive (not editing the model), native Smart UV Project 66 degrees, fraction margin 6/2048 and outer 2px padding. Use two fresh single-thread Blender processes; require float32 UV2 plan equality. Reuse paired-atlas encoder for the new UV2 per-corner map; verify original position, normal, UV0, order, material and hierarchy. This is a charting proxy, not recovery of the pre-export master or artist-reviewed unwrap. Reject ambiguous or altered proxy topology, never repair silently.

Global independent triangle intersection audit, UV island connectivity via shared position+UV2 edges, inter-chart distance lower bound and violations, border 2px, minimum altitude 1.25px, zero overlap and zero out-of-bounds. The 1e-6 pixel geometric contact epsilon and 0.001px margin readback allowance are explicit; keep existing native UV corner tolerance 3e-5. Require higher occupied area and fewer charts versus adaptive paired-cell atlas on the same input at 2048. No new lower acceptance threshold. Native Blender and historical-compatible Godot audit actual UV0/UV2 triangle correspondence and recalculate global metrics after import. Exact historical A/A, atlas A/A and same-level historical/atlas PNG/RGBA equality required. All nine real levels in independent matrix. Any blocked structural target is reported, not silently simplified or stretched. UV2 does not change material texture bindings. Normal maps still use UV0. No scene-persistence or baking claim for this new atlas yet; validate those after geometry/visual gate. Preserve existing 54-comparison compatibility workflow, raw authored route, 520 gate, Next-Gen contracts and assets. No production changes or merge.

Local evidence: owner archive Blender SHA 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc; Blender 5.3.0 RC f78a5e153839 executed chart planner on four synthetic triangles in two separate primitives, one with duplicated position rows at the diagonal. Output retained two continuous charts. This is native planner smoke only, not vehicle certification. New full fleet test NOT_RUN at commit. Four exact Next-Gen packages still unavailable locally.

## First native matrix and isolated repair experiment
Exact 3604fe31be452fa145480e40666f0abe08f8154c: 195 contracts PASS (46743082915),
compatibility chain 9/9 PASS (46743082907), 54 exact comparisons.
Connected atlas 46743083141 FAIL all nine at structural gate; coverage
47.47–51.77%, 0 degenerates, 0 out of bounds, 0 interchart gap
violations; 2012 overlaps 11/10/11, GT 0/0/0, endurance 20/9/4.
All nine violate 1.25px altitude. Native importer and baking NOT_RUN.
New independent repair route retains safe connected charts and splits
only charts with internal overlap, degeneracy or insufficient altitude.
Experimental singleton canonical UV2 reparameterization is NOT an
artistic quality or density claim. First-fit deterministic shelf pack
with per-chart minimum altitude 1.27px, 4.02px spacing and 2.01px border;
binary search common scale, fail if infeasible. Original connected
workflow unchanged; repaired route must pass identical coverage,
chart-count, UV0/corner, overlap, native and exact visual gates.
No approved asset changes or version promotion. Stretch, baking,
persisted atlas and Next-Gen remain unverified. New CI NOT_RUN.

## Recovered runtime and render regression

At c42296a the repaired 2012 LOD0/1/2 passed the structural and native UV
gates locally. Historical and atlas A/A captures were stable. Full-detail
historical/atlas A/B differed by 4/3/2 pixels. The GT matrix differed by
1272/1269/1270 pixels and endurance by 1250/1254/1259 pixels.

A separate ordered workflow tests the corrected Godot import. It uses the same
repair plan, binds the source PBR tangents into the atlas GLB with the existing
append-only serializer, and reports the standard compatibility import's A/A and
A/B separately. For Godot, a staging post-import script matches each oriented
face to the corresponding verified source LOD, checks normal and tangent values
and restores its draw order. Only the packed indices change in this import.
The historical reference is an editor build input. The strict native corner,
atlas quality, PBR, mesh and exact PNG/RGBA gates run against the reloaded
candidate. Standard GLB visual identity is reported independently in
`standard_import`; the ordered result applies to this pinned Godot import.
The original `--layout repair` and `--layout connected` controls remain
available. No game assets are promoted by this experiment.

## Persisted connected atlas experiment
Exact head dabb9a1568a73362e840a74a6ff24991957738ff, contracts 200 PASS (47339122826);
connected, repaired, ordered, compatibility and authored workflows PASS
(47339122681, 47339122703, 47339122644, 47339122577, 47339122704).
Legacy automatic workflow 47339122640 still FAIL four default A/B cases;
no gate removed. Connected plan has occupancy 51.73–63.75% and minimum
altitude 1.304–1.542px across nine levels, zero overlap. The prior
compatibility fingerprint fixture passed nine UV0-only scenes at PR26
7a84f85c57b0cb9923696945c3d59127d0756baa (46962112315).
New optional --persist gate on connected layout only in a separate
workflow: preserve the existing GLB/UV2/native/visual gates; bundle
already-imported materials via the existing compatibility fixture;
fresh scene-only project, reject external dependencies; exact pre/post
mesh buffers, UV2 and tangent byte fingerprints and texture payloads,
repeat native PBR and global UV correspondence/overlap/altitude tests,
and three exact pixel comparisons. No source assets modified. This is
not baking validation, physical GPU performance or artistic approval.
New unit tests and native matrix NOT_RUN at commit.
