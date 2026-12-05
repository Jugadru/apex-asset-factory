# Legacy compatibility bundle — isolated experiment

Base 051cee64a6ae732ecedd92d9a4528304b06af1d3. Contracts 185 PASS (46736941278). Authored profile diagnostic run 46736941290: GT/endurance LOD0 historical_no_auto exact PNG and RGBA, A/A exact; texture handling changes 25525/12055 pixels and disabling tangent generation 89648/79551. Historical control and authored control reproduced. 2012 result not yet complete at branch creation. This does not imply full-chain or runtime approval.

New branch is intentionally separate from PR25 to avoid cancelling running native checks. The historical import profile is copied from the exact fresh same-GLB reference; only generate_lods switches false. Preserve image handling, remapping, normal-map tangents, materials and all other params. Test all nine existing procedural levels, strict native triangle/UV0/PBR and exact historical A/B and editor A/A. Save imported PackedScene with FLAG_BUNDLE_RESOURCES, then copy only the scene into an empty project and rerun native audits and exact A/A, historical/bundle and editor/bundle A/B. All 11 transitions per family must match in a separate bundle-only project. No copied GLB, extracted textures or .godot cache in isolated projects. The historical and Next-Gen workflows and 520-count gate remain unchanged. Direct GLTFDocument equivalence, serialized tangents, UV2, baking, Next-Gen 16-level native revalidation and production promotion remain open. Experimental bundled portability is not raw GLB portability. No version or approved asset changes. Native tests NOT_RUN at commit.

## First native result and texture embedding correction
Run 46739015630 at 94c95a869c28933d2e0c9a215c1d7baff83313ca: all nine levels reached isolated
scene readback after native editor PBR/UV0/count and exact historical
A/B and editor A/A gates. All nine FAIL at isolated readback: missing
external res://.godot/imported/*.ctex, despite FLAG_BUNDLE_RESOURCES.
No successful isolated chain or production promotion. Prior profile
diagnostic completed in all three families: historical_no_auto exact
for all LOD0 (2012 job 142963261009, GT/endurance as above).

New experiment: in graphical Compatibility runtime, read each distinct
active material Texture2D image from the already imported texture,
create an internal ImageTexture without recompression or mip generation,
and require immediate exact image format, dimensions, mipmap presence
and byte payload readback. Reuse replacement resources by source
identity; leave mesh arrays, indices and other material properties
unchanged. Repack scene and reject external dependencies. Record texture
payload hashes and explicit editor PASS receipt before bundling. Repeat
the existing isolated native audit and exact historical/bundle,
editor/bundle and bundle A/A pixel checks; no tolerance increase.
ImageTexture GPU sampling or serialization may differ; no claim of
equivalence until measured. No changes to approved GLBs or original
profiles, no raw GLTF equivalence claim. Local runtime still ClientError.

## Validated compatibility bundle baseline
Exact commit 104068c4b1d22dbc11f52fa532ef0856a098690f, CI 46739715624: all three native
jobs PASS, nine scenes, 45 exact pixel/PNG comparisons, 33 transitions.
Zero external dependencies; each level embeds 24 distinct textures
for 2012 and 30 for GT/endurance. Native triangle/UV0/PBR checks and
editor/bundle native count receipts identical. Record exact source and
bundle SHA256 and original per-level receipts in
evidence/legacy-compat-bundle/104068c.json. This is a scoped native
software-rendering result, not production release or 520 autoLOD
recovery. Direct GLTFDocument, UV2, serialized tangents, baking,
physical GPU, Next-Gen 16 levels and human approval remain separate.

Next gate: graphical before/after resource fingerprint in two
independent processes, comparing exact surface vertex/attribute/skin/
index buffers, format/counts, primitive, per-node transforms, material
names and every bound Texture2D image payload/format/size/mips. Require
identical full fingerprint and SHA256. Existing nine-scene tests
unchanged. This checks resource contents beyond the original camera;
does not prove all material scalar properties or all-view rendering.
New test NOT_RUN at commit; no changes to export or approved assets.
