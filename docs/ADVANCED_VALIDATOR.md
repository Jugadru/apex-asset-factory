# v0.1.1 — Advanced Asset Validator (candidate)

AF-B007, AF-B008, AF-B009 (partial), AF-B021 (partial). The new validator runs before Godot import and fails closed on unsupported GLB features. The supported subset is static, untextured, indexed triangles with POSITION/NORMAL/TEXCOORD_0, one embedded BIN buffer, no extensions, four named wheel nodes, one reachable scene. It bounds file/JSON size, records and decoded rows; checks chunks, duplicate keys, finite binary data, ranges, offsets, stride/alignment, actual declared min/max, indices, counts, unit normals, zero-area triangles, basic PBR values, node references, cycles and coverage. It is not a full Khronos validator; future textured/skinned/animated assets require additional profiles. UV overlap, winding vs normals, near-degenerate thresholds, wheel pivots, geometry scale/placement, material quality, and physical GPU remain NOT_RUN.

```sh
python3 tools/asset_factory/validate_glb.py /path/asset.glb --budget 8000
python3 tools/asset_factory/validate_glb.py /path/first.glb --compare /path/second.glb --budget 8000
python3 -m unittest discover -s tools/tests -v
```
Comparison reports binary identity separately from same-layout numeric equivalence (absolute tolerance default 1e-6, capped at 1e-4; integer indices exact). No arbitrary mesh equivalence, no canonicalization or byte reproducibility claim. Changes to ordering/metadata can fail comparison intentionally. Native repeat execution and representative multiple seeds still needed. Original migration manifest retained: intentionally evolved build.py verified against historical Git object; all other imported blobs verified in current checkout. CI fetches full history, tests stacked PR base migration/v0.1.0 and main. No automatic promotion, no game change.

The decoder accepts up to 360,000 unsigned scalar index entries per accessor. Other accessor formats share a budget of 320,000 rows per document. The combined ceiling is 820,000 decoded rows per GLB. These caps control decoder capacity independently of the vehicle triangle budget and required attributes.

Vehicle requests may specify up to 180,000 triangles. Each request sets its own budget. The additional decoded rows allow for UV coordinates and vertices duplicated at UV seams.

### Standalone wheel component

Run `python3 tools/asset_factory/validate_glb.py component.glb --profile wheel --budget 180000`. The profile validates the static indexed geometry, materials, UV0, normals, scene reachability and budget. It accepts one named wheel assembly root with separate mesh nodes identified by the underscore-delimited roles tire, rim and hub. The triangle budget includes repeated mesh instances. Wheel triangles must have a noncollapsed UV0 mapping. Use this profile for individual wheels. Existing vehicle requests retain the four-corner contract. A PASS describes the local GLB inspection. Production distribution requires its own rights and approval record.
