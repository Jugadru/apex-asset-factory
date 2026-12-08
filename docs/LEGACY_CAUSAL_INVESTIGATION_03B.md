# Legacy causal investigation — v0.3.0.3B

Native regression run 46551077426 compared two pinned revisions. Both returned 464 automatic surface LOD entries against the later strict target of 520, with 906 degenerate UV0 triangles in generated levels and zero in the repaired base. All six base geometry comparisons passed numeric/topology checks, all historical map/tangent counts and 11 switch steps passed. 2012 LOD0/1 differed by 1/3 default pixels and 0/1 full-detail pixels, maximum channel delta 1. Exported source attributes differ by at most 1.1920928955078125e-7 across all six; two cases byte-identical. No inference of new native approval.

Source comparison: 51/57 original tools/asset_factory blobs unchanged, including both generators, all procedural layouts, build.py and secure_run.py. The six modified files are material_factory.py, pbr_blender.py, pbr_godot.gd, request.schema.json, stage_pbr.py and validate_glb.py. Small source export differences arise before PBR; thread scheduling is a hypothesis, not a proven cause.

Godot pinned ed1daf0bf: importer_mesh.cpp:669-675 checks UV0/UV2 closeness for equal-position remap; :725-754 fills only normal/color simplification attributes; :788-801 passes them to meshoptimizer; :825-839 remaps generated indices to original rows. resource_importer_scene.cpp:2742 defaults normal_merge_angle=20; :2837-2846 generates LODs before optimize_indices. This suggests testing before packing, not changing atlas or deleting levels. References: https://github.com/godotengine/godot/blob/ed1daf0bf/scene/resources/3d/importer_mesh.cpp and https://github.com/godotengine/godot/blob/ed1daf0bf/editor/import/3d/resource_importer_scene.cpp.

Five probes: original untextured pre-repair, repaired untextured, PBR default, same PBR bytes with compression disabled, direct GLTFDocument + ImporterMesh.generate_lods(20,0,[]) prior to ArrayMesh packing. Report counts by surface, exact zero and double scalar area vs native vector arithmetic, geometry zero and new triplets, with bounded examples. Direct route has no editor index optimization, so compare aggregate counts, not exact indices. Additional same-generator export A/A twice default threads and twice single-threaded for 2012 LOD0/1, with deltas by GLB attribute. No quantization, source geometry rewrite, simplification change, gate relaxation or release. Original strict comparison still runs and fails if any existing gate fails, regardless of diagnostics. Local container access failed; CI uses pinned archives. New diagnostics not yet measured when committed. Foundation unchanged.

## Results — CI 46561495902 (81e3197669e7b9045499e64757d00e8eb941a79e)

157 contracts PASS; strict native FAIL all six cases. Original/base UV0 degenerate counts 84/84/84/164/128/172, total 616; repaired bases zero. Original generated UV0 counts 208/182/162/465/339/484. Repaired untextured, PBR default and PBR uncompressed all yield identical per-case UV0 degeneracy counts 168/142/122/153/149/172 (906 total), all exact zero area even with scalar double arithmetic. All three routes yield 93/65/45/105/53/103 automatic surface levels (464). Several offending triangles have equal UV coordinates at two different vertex rows, positive geometric area and new index triplets. Compression is not necessary for the defect. GT LOD2 uncompressed also reports two generated geometric zero-area triangles, not found under compressed readback. Do not infer that compression fixes geometry.

2012 LOD0/1 same-generator repeated default and one-thread exports are byte-identical in all three tested comparisons. Between independently rebuilt reference and candidate, only TEXCOORD_0 differs: 90/96 rows, max delta 5.960464477539063e-8; positions, normals and indices exact. Thread scheduling is not supported as the explanation by this sample; underlying UV arithmetic difference remains open. Default/full-detail differences remain 1/0 and 3/1 pixels. No rounding or relaxed gates.

Prepack route INCONCLUSIVE on all six; old diagnostic retained only final shutdown warnings, hiding the original error. Replacement uses GLTFState.get_meshes/get_nodes directly without scene instantiation or editor import, preserving node instances; locally the direct resource API executed on the prior synthetic two-triangle fixture under exact Godot 4.7.2 archive hash. This is not a native vehicle result. Sweep normal_merge_angle 5/20/45 using separate identical GLB copies to distinguish sensitivity to merging; no new profile selected. Error receipt now preserves initial ERROR lines. Existing strict gate and historical evidence unchanged; fresh CI required.

## Reproduction — CI 46710525481 (f38517bf733d52309ffe85b33ab1787a5e61d52e)
158 contracts passed (46710525544). All six native cases failed strict gates.
Prepack now MEASURED in all six: same 464 generated levels and 906 exact
zero UV areas as repaired/PBR routes. Angle 5 and 45 changed level counts
but did not change generated degeneracy counts in any case. This locates
the issue before ArrayMesh packing, not a compression-only fault.
GT LOD2 prepack also reports two geometric zero-area triangles. The
2012 LOD0/1 reference/candidate source differed only in UV0, 94/88 rows
(max absolute delta 5.960464477539063e-8). LOD0 repeated exports matched;
LOD1 default repeats differed in 8 rows, single-thread repeats matched.
This is evidence of run variability, not proof of a general threading fix.

New controlled UV0 crossover diagnostic: require identical source
documents, isolated float32 UV views and identical bytes elsewhere.
Transplant reference UV0 into a disposable candidate copy; rerun the
same repair, PBR generator and captures for no-op control and crossover.
Compare against original candidate/reference captures in default and full
detail. Reject aliases/overlapping views/non-UV drift. Record exact PNG
and RGBA results; do not alter source receipts, strict gates, LOD counts,
or promote based on diagnostics. Run for 2012 LOD0/1 and Endurance LOD0.
Native result NOT_RUN until fresh CI. Crossover is a cause-isolation
experiment, not a production UV patch.
