# Dependency audit — 0.3.0.3B

Baseline 953a88903f5666197d0b0816eb13bd0308c1c53a (144 contracts PASS, run 46541098299). PR #17 and #18 closed without direct merge; #22/#24 integrated. Do not delete or revert their ancestors globally.

| Consumer | Dependency before | Decision |
|---|---|---|
| next_gen/integrate.py | explicit_lod.validate_policy (#18) | extract exact read-only policy |
| next_gen/integrate.py | serialized_tangents.geometry/rows (#19) | extract exact read-only accessors |
| next_gen/integrate.py | visual_isolation.unpack (#18) | extract exact read-only GLB parser and SHA |
| next_gen/run.sh, integrate.py, godot/gt_vehicle.gd | explicit_lod_controller.gd (#18) | keep exact bytes and path; needed by authored four-level runtime |
| next_gen/recover_order.sh | native_index_order.gd (#19) | keep diagnostic only, not part of default verified importer |
| tools/asset_factory/stage_pbr.py | independent/paired/adaptive UV2 (#17) | retain opt-in historical functionality and strict gates; no use in new Next-Gen staging |
| historical native CI workflows | original branch-specific conditions | retain as historical experimental checks; not evidence for candidate |

Extracted shared functions verbatim to authored_mesh_contract.py; legacy imports remain aliases, not duplicate implementations. New tests verify identity and isolated import graph. No change to geometry, policies, tangent algorithms, GLB bytes, renderer or controller. No tests removed. No claim of new native proof.

PR #19 remains open/draft; last run 46326404168 failed all three native jobs (2012, GT, endurance) on strict serialized tangent visual/native gates. Do not merge as a standalone fix. Keep useful accessors and provenance; #22's corrected import uses preserve_authored_mesh.gd rather than the failed recovery path.

## New blocker identified
The standard Next-Gen integration_native.sh, verify_editor_import.sh, portable_scene.sh and verify_bundled.sh still enumerate three vehicles. The bridge integration-lock.json and VEHICLES omit Endurance E04, while run.sh supports its generation. The separately registered E04 evidence is valid historical evidence but not a four-vehicle repeat of the common bridge. Before native revalidation, extend the existing bridge and runner coverage with the exact E04 package manifest, test four-vehicle staging and preserve the three previous hashes. Do not use an artistic approval manifest in place of the actual package manifest; verify source/package identity. No private package downloaded in this change.

Native rerun: NOT_RUN. Candidate promotion: BLOCKED.

## Follow-up — four-vehicle roster

PR #19 Asset Factory closed without direct merge (2026-12-01 UTC). E04 roster added to the common bridge and five runners using the approved game manifest and exact input file hashes. No assets, geometry or profiles changed. Native revalidation still NOT_RUN pending packages; historical gate remains separate.
