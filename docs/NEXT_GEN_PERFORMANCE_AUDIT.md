# Next-Gen performance audit (post 0.3.0.3.1)
Baseline: merged PR #22, dec918307c2eead244a1f0a19ae360f318fde223.
Do not change homologated source GLBs or their importer. This read-only
audit summarizes the existing corrected 40-car GTX 1650 / Compatibility
1280x720 aggregates in evidence/next-gen-editor-import/benchmark-40-cars.json.

Run:
```sh
python3 next_gen/performance_audit.py evidence/next-gen-editor-import/benchmark-40-cars.json
python3 -m unittest discover -s tools/tests -v
```
The comparison uses (explicit minus fixed LOD0) / fixed LOD0 for each
metric, with no extrapolation to races. The prior benchmark shows fewer
primitives but not lower p50 or p95 in any family. Draw calls remain high,
particularly M01 (6816 explicit). These aggregates alone cannot establish
causality or a memory limit for heterogeneous grids.

Next native experiment: measure CPU submission, renderer/GPU frame times,
surface and material counts, draw calls and texture/buffer memory separately.
Compare the unchanged baseline against opt-in batching of static compatible
parts only; preserve independent wheels, DRS, steering, damage and painting.
Require exact visual and pivot regression checks per LOD, and repeat fixed and
explicit modes at 1/10/20/30/40 cars. Test mixed liveries, shadow settings and
a real scene separately. Record physical GPU driver, renderer and repetitions.
No new performance measurements, no version increment, no production
publication. The production catalog still lists only the previously authorized
wheel; vehicle distribution requires separate exact-hash authorization.
