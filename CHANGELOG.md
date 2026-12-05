# Changelog

## 0.3.0.3B — candidato (não homologado)

- Nova tentativa sobre main homologada, preservando #22 e #24. Congelamento e testes dos recibos históricos dos 16 LODs explícitos. Reexecução nativa do candidato pendente; sem merge automático.

## 0.3.0.3.1 — Next-Gen homologada

- GT RC3, Monoposto 2012 C02 e Monoposto moderno M01 com LODs explícitos, bake PBR e equivalência visual nos 12 LODs.
- Aprovação artística do M01 vinculada ao manifesto e FAST oficial aprovado no SHA candidato do jogo. [Recibo de homologação](evidence/next-gen-pbr/homologation.json)

## 0.2.1.2 — GT & endurance candidate
- Schema 5: separate continuous body and canopy geometry, wheel arches, profiled wing, GT roof panel and endurance dorsal fin. Earlier schemas retained.
- 45 tests, 32 analytic combinations and two native builds PASS; 84 sampled shell clearances each. 3888/3956 triangles and 26/27 meshes. No collision certification, artistic acceptance, LOD or production approval.

## 0.2.1.1 — cockpit and suspension detail candidate
- Recessed chassis, seat/backrest, steering, 2020 halo proxy and 20 visual suspension links; GLB cavity checks, schema 4 with schemas 1–3 retained.
- 41 tests, 144 analytic layouts and four native builds PASS, 3436–3608 triangles, 51–53 meshes. Two 2020 builds byte-identical; no universal determinism claim.

## 0.2.1 — era-inspired vehicle candidate
- Three stylized eras with rounded chassis, tapered sidepods/airbox and profiled wings; preserved schemas 1 and 2.
- 37 tests and 144 analytic combinations PASS; three native builds PASS, 3072 triangles / 36 meshes each. No GT/endurance, detailed cockpit or texture/LOD production approval.

## 0.2.0 — modular vehicle candidate
- Three body profiles, two tire widths, seed-dependent geometry, separate 36 components and direct metre layout.
- Exported wheel/hub pivot, radius and axle checks. 34 tests PASS; two final balanced native builds and earlier wide PASS. Final wide batch timeout; remaining variants/native legacy pending. No production approval.

## 0.1.2–0.1.5 — hyper infrastructure candidate
- Immutable local registry, transactions, backup/restore and explicit selection/rollback.
- Bounded process runner and filtered environment; signed local package gate, offline Lab receipts, native acceptance harness and blocker tracker.
- CI 46019032367: 28 tests PASS, including prebuild reservation and release. Four exact-source-subset native builds and three numeric comparisons PASS; GLB bytes differ. No complete local clone, physical GPU or production approval.

## 0.1.1 — advanced validator candidate
- Strict bounded GLB subset validation in the build before Godot import.
- Same-layout numeric repeatability comparison, separate from byte identity.
- Adversarial tests and preserved historical provenance. First CI: 17/17, run 45928355798. Native candidate re-execution pending; no promotion.

## 0.1.0 — migration candidate
- Move original vehicle build, schema, fixtures, tests, docs and catalog from source PR #184.
- Pin necessary shared tools by upstream blob hashes; no game runtime or private lab.
- Preserve AF-B001–024, AF-R001 and historical evidence. AF-B001 resolved; migration and CI pending validation.
- Add hosted Python contract CI. No assets promoted; no distribution license implied.

### 0.2.0 follow-up
- Completed wide, low-drag and legacy native reruns; AF-B017 scoped PASS. No asset approval.

## 0.2.2 — automatic procedural LOD candidate
- Three derived detail levels for schemas 2–5, actual category QA and triangle budget gates, isolated Godot distance switch with hysteresis, primary registry rejects derived variants.
- 51 tests PASS; nine native variants across three categories, 42.57–55.97% triangle reduction at LOD2. Outer timeout history retained; no FPS/VRAM or gameplay claim.

## 0.2.3 — advanced body modeling candidate
- Opt-in schema 6, curved GT/endurance shell and canopy, swept lights, surface-density LOD, prior schemas preserved.
- 55 tests, 96 analytic combinations, four native builds and separate GT switch fixture PASS. No artist approval or production promotion.

## Review follow-up
Native schema 2/3 and curved endurance lower LODs completed. Four numeric repeat comparisons PASS (one binary identical). 15 new builds, 55 switch steps and 12 exact targeted unit tests PASS. Current remote CI remains FAIL with inaccessible logs and no recorded steps; no complete current suite or CI success claim. See https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.2.3-advanced-body/evidence/v0.2.3-review/summary.json. No new blocker closed; no promotion.

## 0.2.4 — detailed wheels and brakes candidate
- Schema 7, GT/endurance only: rounded tire, annular rim, hub, five spokes, brake disc, caliper, central nut. LOD geometry and exact wheel vertex/pivot/material QA; previous schemas unchanged.
- Native variants PASS and two independent 11-step Godot switches. No artistic/production approval. https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.2.4-wheel-brake-detail/evidence/v0.2.4-native/summary.json

## 0.2.4.1 — era-specific openwheel assemblies candidate
- Opt-in schema 8, three original wheel profiles, prior body and pivot contracts preserved, exact seven-part preview selection.
- 66 tests, nine native variants and 33 switch checks PASS; no promotion. https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.2.4.1-openwheel-detail/evidence/v0.2.4.1-native/summary.json

## 0.3.0 — original material and texture staging candidate
- Opt-in PBR base-color modulation and packed metallic/roughness, original embedded PNG maps, source receipt and exact canonical validation; six native variants and 11 LOD switch checks PASS.
- UV area audit; normal maps, UV repair, baking and production approval pending. https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.3.0-material-texture-factory/evidence/v0.3.0-native/summary.json

## 0.3.0.1 — UV degeneracy repair candidate
- Opt-in UV repair with local planar projection, exact indexed geometry/valid UV preservation and native import count gates.
- Six PBR variants, 716 to zero collapsed UV triangles, 11 switch checks. Overlap/atlas/normal maps and baking pending. https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.3.0.1-uv-repair/evidence/v0.3.0.1-native/summary.json

## 0.3.0.2 — procedural normal detail candidate
- Optional original periodic normal tiles with explicit UV repair and native tangent checks; six variants, 11 LOD switch steps. High-poly baking remains pending. https://github.com/Jugadru/apex-asset-factory/blob/feature/v0.3.0.2-normal-detail/evidence/v0.3.0.2-native/summary.json

## v0.3.0.3 — UV atlas candidate
- Optional deterministic secondary UV layer; preserves indexed corner geometry, normals and UV0.
- Conservative exclusive triangle cells, coverage and density diagnostics; baking and native evidence pending.
