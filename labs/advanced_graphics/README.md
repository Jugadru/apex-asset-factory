# APEX Advanced Graphics Lab — AGL-001
Experimental, independent; never a release gate for Motorsport Manager. No merge into production.
Stable reference (user-designated): 016d7b265431aa5b64f0393581427b6b955e5149.
Experimental starting point: 399d432e0857b5fa3df3d7e6ed6399586213d52f, PR #29, eight commits ahead, zero behind.
Historical CI: https://github.com/Jugadru/apex-asset-factory/actions/runs/47703609364 — 0/3 native jobs; all six pairs fail authored normal drift. Previous baking PASS, sampled correspondences 1260/1260 recovered over 492128 samples. No full normal/PBR qualification.
## Actual local evidence, 2026-12-06
Pinned archive SHA256 verified: Blender 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc; Godot cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4.
Blender 5.3 RC f78a5e153839: synthetic 200 cases, shared 2/100 failures max angle 0.12729757358076652 degrees, split 3/100 failures max 0.6132485736668888. Split topology alone is not a fix. The two batches use different draws from the same seed, not paired samples.
Godot 4.7.2 ed1daf0bf: headless mathematical handedness control PASS, NOT a visual test.
C++ g++ scalar vs AVX2: 262147 finite nonzero vectors, max component error 0, squared unit error 2.56881e-7, median scalar 1.10864 ms vs selected 0.141919 ms. Synthetic isolated kernel, scalar baseline compiled with auto-vectorization disabled; no whole-pipeline speedup claim, non-AVX hardware NOT_RUN.
## Reproduce
```sh
blender --background --factory-startup --threads 1 --python-exit-code 1 --python labs/advanced_graphics/normal_drift_probe.py
godot --headless --path labs/advanced_graphics/godot --script res://probe.gd
g++ -std=c++17 -O3 -ffp-contract=off -fno-tree-vectorize labs/advanced_graphics/normal_simd.cpp -o /tmp/agl_simd
/tmp/agl_simd
```
The normal probe reports expected experimental failures without promoting a candidate. Original allclose gate unchanged; new telemetry logs offending corner, face and magnitude. Full branch-only native workflow preserves prior matrix and acceptance thresholds. Local checkout of target SHA BLOCKED (DNS); uploaded source archive is older. Physical GPU, complete new matrix, rendered PBR, full vehicle tests and direct Mikk replacement NOT_RUN or pending CI.
## Research roadmap
AGL-002 direct reference MikkTSpace callbacks using serialized normals/UV2/triangle order; compare against Blender, Godot and mirrored/degenerate seams. Keep signed tangent convention and existing checks. https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html
AGL-003 ownership-aware padding and full filtered mip footprints; reject cross-chart contamination and negative Z, compare against authored and uncompressed references.
AGL-004 lit PBR and AO, multiple cameras/light directions, material/LOD metrics; keep AO separate from direct lighting; texture compression RGTC and KTX2 only after verification. https://docs.godotengine.org/en/4.7/tutorials/assets_pipeline/importing_images.html
AGL-005 portable SIMD, deterministic tile parallelism, independent baselines and end-to-end profiling. AGL-006 physical GPU bake with CPU comparison; AGL-007 mixed grids, 3D captures and compatibility. No automatic transfer; promote only individually proven changes via separate reviewed PR.
