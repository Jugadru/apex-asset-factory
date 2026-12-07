# 03B production review / experimental separation

Decision 2026-12-07: continue the original product separately from Advanced Graphics Lab. This branch is a review candidate, not an approved release.

* Official factory main: d130b0c608685f2709eb63313b540abca097a4f4 (0.3.0.3.1).
* Current geometry/texel checkpoint: 016d7b265431aa5b64f0393581427b6b955e5149, CI 47696907866, three native jobs PASS, nine LODs and six scalar/color/AO pairs qualified. All 14,305,181 rasterized texels resolved. This does NOT qualify cross-LOD normal maps, runtime mipmaps or lit PBR.
* Experimental line: PR #29, experiment/intelligent-projection-lab-03b, 399d432e0857b5fa3df3d7e6ed6399586213d52f, CI 47703609364 FAIL. Eight post-checkpoint commits remain on that branch, not in this candidate.
* PR #25 head a20c8df00bd5e5c7c4cbfd4e08fc286ab5761d62 is one commit beyond the shared ancestor 661dbf82a4e5681a19c826cef387181745f147bb. Its final legacy native ladder experiment failed CI 47510458321. Keep that work and PRs #25–29 intact; do not pretend that historical 520-LOD gate is approved. PR #26 is a separate compatibility experiment; #27–28 contain partial results. No automatic merges.
* The four Next-Gen vehicles and their historical integration locks remain distinct from the three procedural family candidates. Do not overwrite approved models or infer permission from request JSON. Existing stable production can continue without the experimental branch.

## Exit contract for this review step

Re-run the already defined current-quality, self-baking, AO and scalar correspondence gates on this PR head. Generate production-review.json per family, with exact GLB hash, component/material inventory, triangle budgets and actual embedded UV0 material route. No runtime UV2 map binding, new graphics algorithm, asset distribution or change to sporting state. Manifest PASS only means the inventory is consistent with the same-run qualified files. It does not establish production approval.

Before any asset replacement: human review tied to exact GLB hashes, provenance/rights, verify the chosen game's current adapter and physics-independent pivots, and an authorized staging handoff. Game integration is a separate PR with existing FAST + targeted regressions on its exact SHA. Physical GPU performance is NOT_RUN unless measured. Historical equivalence failure and large cumulative diff require review; no merge or release authorized here. This step does not change AGENTS.md or bypass existing required checks.
