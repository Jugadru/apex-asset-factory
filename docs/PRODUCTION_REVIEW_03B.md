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

## Production review follow-up

Exact head a4d4d1e, CI 47871064072: all three native families completed current geometry, self-bake, AO and six scalar transfers with zero unresolved texels; manifest failed with "unsupported document fields". Contracts 47871064589 passed 251 tests. Seven historical branch-specific workflows were skipped, not passed. The cause is a raw/untextured GLB reader applied to the final embedded PBR GLB with VEC4 tangents. Use the authored reader, validate final attribute and embedded texture bindings, count actual triangles, and retain identical source hashes and native prerequisites. Do not weaken the raw GLB validator or strip textures for the check.

The game at inspected main snapshot 66bd304d36f03e8e02fc0656632273b5490a7acb has qa/next_gen_fleet/stage.sh, qa/endurance_e04/stage.sh and scripts/presentation/gt_rc3_preview.gd. The latter explicitly loads four LODs, thresholds 18/30/45, and expects its own Next-Gen contract and materials. The procedural review candidates here are a DIFFERENT three-LOD family (25/70 m, 3 m hysteresis). Never overwrite those four-LOD paths, pad the ladder by duplicating a GLB, or assume the same wheel radius. This review exports per-corner radius, pivot, independent spin/steering/suspension/service names and caliper exclusion from spin. A native authored switch fixture checks the exact final GLBs' component/material/transform signature and 11 distance transitions; this is NOT a motion or game FAST test.

Integration sequence after the new review passes:
1. Obtain approved source/provenance and explicit human approval tied to each final GLB hash; stage only into a separate opt-in candidate path outside the existing Next-Gen assets.
2. In a separate game PR on current main, use the existing presentation/track API with a three-level policy and manifest-derived wheel radii. Validate direction, spin, caliper, service, suspension and LOD switching during motion. Do not change sporting physics or activate the preview by default.
3. Run current game FAST + targeted 24-car visual/articulation and replay/authority regression. Compare physical GPU only where measured. Keep old assets and fallback. Release or publication requires separate approval.

No asset publication, game commit, motion gate, or game FAST performed by this follow-up. Native review on the new SHA remains NOT_RUN until CI completes. All research commits on PR #29 remain untouched.

## Identity recovery follow-up — 2026-12-08

The immutable approval lock remains tied to source 20d452a and run 47890157754.
Run 47940530598 (fbd6ee6) reproduced 7/9 final hashes; Endurance LOD0
and LOD1 differed. Run 47967635339 (9670ead) reproduced 7/9: Endurance
LOD0 recovered exact identity, GT LOD1 and Endurance LOD1 differed.
All nine current native geometry/self-bake/detail gates passed on 9670ead;
the review identity gate correctly failed for those two levels.
Contracts run 47967635350 passed 256 tests. 28/36 native 960x540 images
were generated and retained (2012 12, GT 8, Endurance 8).
Capture artifact IDs 16128006372, 16126899063, 16127768293; no GLBs.
The downloaded archives and each capture SHA were checked independently.

Comparison of full connected-uv2.json receipts from the three runs:
six hashes differ together whenever a level varies, beginning with
structural.source_sha256 (UV0 repaired GLB before atlas), then
structural.atlas_sha256, serialized_tangents.reference_sha256,
parent_sha256, sha256 and standalone_glb_sha256. The non-list scalar
metrics compared are unchanged. This is not proof of equality of every
vertex or texel. Historical raw bytes and repaired bytes were not
retained, so the precise original float/component difference is unknown.
Do not blame atlas projection or baking without evidence.

Predeclared targeted experiment: GT LOD1, Endurance LOD0 and LOD1,
two independent default exports and two single-thread exports per level.
The normal factory build still uses the same default as before.
Report raw and repaired byte hashes, exact attribute/index row deltas
by named component/material, metadata differences and fixed pair comparisons.
Execute all four trials even if a matching pre-atlas digest occurs.
If initial final identity fails and a trial matches the independently
recorded historical pre-atlas hash, evaluate the first such trial in fixed
order using existing native geometry, UV, tangents and visual gates.
Accept for capture only after final SHA, inventory and articulation exactly
satisfy the immutable lock. No lock update, no arbitrary rounding or
normalization, no retry-until-green. The newly qualified exact copy inherits
the prior same-bytes lock evidence; do not claim fresh all-LOD transfer
was run on the recovered copy. Retain diagnostic JSON/logs and capture
images, not GLBs. All new native results remain NOT_RUN pending CI.
Actual delivery/staging of nine GLB files remains blocked until an
authorized non-public handoff is available; in-run reproduction alone is
not durable recovery. PR #29 and game PR #245 unchanged; GE-01 blocked.

## Identity follow-up — 2026-12-08

CI 47977774003 at 3587518: 12/12 controlled exports succeeded, GT and 2012 families passed review recovery, Endurance LOD1 alone failed exact identity. Eight of nine locked GLBs were reproduced in the runner and 32/36 captures generated. Contracts 47977774075 passed 259 tests. GT LOD1 recovered via default-b and passed native requalification. Endurance LOD1 all four observed pre-atlas hashes differ from the lock; single-thread alone does not establish determinism.

Verified identity-trials.json receipts: the raw GLB changes observed are exclusively TEXCOORD_0, with unchanged POSITION, NORMAL, indices and JSON. GT LOD1 affected Mirror_L, Mirror_R, Taillight_R, WingSupport_R. Endurance LOD0 affected FrontSplitter, RearDiffuser, WingSupport_L/R. Endurance LOD1 affected Mirror_L, RearDiffuser, SideSkirt_L/R, Taillight_L/R. Maximum observed UV coordinate delta 5.960464477539063e-8. Root cause inside Blender bevel/UV evaluation not yet isolated. This is not proof of visual equivalence for every camera or of deterministic export.

The follow-up reuses the pre-existing bounded UV0 recovery on *repaired* GLB copies, only where no individual trial reaches the locked pre-atlas SHA. Require identical masked non-UV byte layout and UV word offsets, use only observed word values from matching layouts, no arbitrary rounding or new lock. Archive reconstruction is a distinct operation from normal generation; staging retains the generated repair separately and checks the reconstructed exact pre-atlas SHA again. Run existing native atlas/tangent/import gates and require final locked GLB SHA and articulation before capture. Failure stays blocked; no claim of generator determinism. New code requires CI.

## Non-public archival handoff

Asset Factory and APEX-Simulation are public GitHub repositories. Do NOT upload GLBs to their Actions artifacts, branches, releases, logs or public storage; retained screenshots/receipts only. A private repo with write access exists (apex-godot-simulation-architect), but it is a separate development lab, not an authorized asset store. Do not modify it by default. Preferred options: owner-controlled local directory outside the checkout, or separately authorized dedicated private archive/CI with restricted access. Run the exact audited production SHA with pinned runtimes in that environment, keep each original-matching GLB immediately in a private persistent folder with SHA-256, byte length, source commit/run and capture receipts; compare all nine to the unchanged lock before transfer. No public artifact or automatic publication. Private runner execution, credential provisioning and destination need owner authorization; no tokens in chat. A successful ephemeral build is not durable recovery. Do not advance GE-01 until actual nine files are retained and verified. PR #245 and PR #29 remain unchanged.

## Recovery continuity and owner-local Asset Vault (2026-12-08)

Run 48077121502: geometry/atlas/self-bake/detail gates passed in all three families; GT exact review passed, Endurance LOD1 and 2012 LOD1 exact identity failed. Contracts run 48077121535 passed 260 tests. Endurance archival search examined 34 combinations over 16 variable UV words; the independent 65536-combination strategy exceeded the remaining predeclared budget. Do not rerun randomly or change the approval lock.

Use prior observed raw Endurance variants from artifact 16132679391 (verified archive SHA-256 d060fe2a1cda144d111f4ce8501f709aea1aafd6efbf354ed05f1dfda52a0cbb). Rehydrate only from the exact raw anchor, verify full raw AND repaired hashes before inclusion, then apply the existing bounded archival search. An absent anchor remains BLOCKED. For 2012 LOD1, artifact 15963233607 independently contains four copies of raw source b245130d6c18aa9fd5bc1106e82606386967e390674b9a9a8e1ba5e890752f03; eight UV words differ from historical-exact 17a064ed. Recover into an isolated source copy, qualify corrected steering/native geometry again and require the original final lock SHA.

The owner-local vault is opt-in only. Use a durable local disk outside all Git checkouts, not a temporary CI runner or automatically shared folder. No cloud or network transfer is implemented. In Linux:
```sh
install -d -m 700 "$HOME/.local/share/apex-asset-vault"
python3 -I tools/asset_factory/production_review_capture.py --family endurance --candidate-sha EXACT_CANDIDATE_SHA --blender /path/to/blender --godot /path/to/godot --workspace /path/to/qualified-workspace --vault-root "$HOME/.local/share/apex-asset-vault"
python3 -I tools/asset_factory/production_asset_vault.py --vault-root "$HOME/.local/share/apex-asset-vault"
```
Run capture in a fresh qualified workspace; do not rerun capture in one with existing review-captures. Existing exact files on the owner's computer can be deposited with the vault CLI --deposit FAMILY LOD GLB. Its exit status is nonzero until all nine are present, even if one deposit succeeded. Back up the vault to an authorized private durable location; owner-only permissions are not encryption or a backup. Never commit or upload GLBs to the public repository. The lock is pinned to Git blob 2654d8df462f4d6facd6d682eeea6dec82025a4b. A 9/9 vault reread receipt is necessary for durable recovery, not human approval or game integration. No GE-01 until actual durable recovery. New code and tests are NOT_RUN until measured.

## Endurance LOD1 local exact pre-atlas recovery (2026-12-08)

Run 48116945361 passed 2012 and GT; Endurance LOD1 retained a mismatch. Contracts passed 265 tests. The historical anchor and observed variants passed authentication, but 136 grouped and 49,728 mixed trials found no match. Independent local Python execution verified the pinned Blender archive (400960200 bytes, SHA-256 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc), and verified Git blob identity of the schema-7 generator, its wheel layout and LOD policy, request and UV repair. One unmodified serial export plus eight cache/read probes exposed 72 additional variable words beyond the prior 24, with identical masked repaired layout 10765711a3f3d64ac4d613f3445ec4e468ae716ba91665c23d790eb41c2fae9c. The local inspection module was the older bundled snapshot; current native contracts remain mandatory.

A component-group search matched the **original** pre-atlas SHA-256 1025b12594e99a691e8430a5b3eb6d6291248fb2bc2175b6ad7d876900c59c98 on attempt 5638 of 5760. The recovered file was 363356 bytes, 8236 triangles. The reconstructed raw candidate f309a47b7a534c7882d9e14152926d61206e6dda3fc2044221f39a3a8d48c612 independently repaired to that same locked pre-atlas SHA. A separate local diagnostic verified the original raw anchor SHA 0a60ca3d2fd3e15c44354919ff0546bda62825382fc2232ac827a6c3ee11022f and repaired anchor db7a6ee6d0e2eab30af2aeb727746605d45900120d044113532a75b9ee93dae9 (253474 trials of a predeclared 262144 coherent raw-anchor space; no CI search limit change).

Only sixteen raw UV words (four groups of four) differ from the authenticated anchor. All sixteen target words are present in a single actual unmodified local Blender export, SHA-256 24e5c2bc2c21527bc7a589aff379ab601baddff072bbffc1ddedb4278015c96f, repaired SHA-256 b1f71561b98721ab059cfa8fba20ff6084b101d81fb5e0f0c3a723127f1a31cf. Rehydrate and authenticate this separate witness; reconstruct the target from its observed subset; require raw and repaired identities; independently verify repaired provenance against the actual current reference and observed pool (never insert reconstructed target into that pool). The original final GLB lock, all native gates, human review and private vault requirements remain unchanged. No GLB bytes uploaded to public storage. Pre-atlas recovery is not final GLB recovery or durable storage.

## Endurance LOD1 native exact; LOD0 independent local witness (2026-12-08)

Run 48132697374 confirmed exact Endurance LOD1 final SHA-256 53f73f2d9484117539092bf3fd5394ec7ff2634c86a89174a8af4d990f8a3a64 and four native captures. All 2012/GT levels passed, including archival 2012 LOD1. Contracts 48132697465 passed 266 tests. Endurance LOD0 alone failed (current d01c56e716d28833adee0d9bed7804fb793547a72e5302bb571148afb1cba04a). Verified diagnostic artifact 16206610809, SHA-256 c886025c90321404ade31565bf5b252585c5b3b5e83f2bdc61523b8f96885dd4: four variable SideSkirt_L UV words, 22 grouped/independent hashes, no match.

Local Python verified pinned archive SHA-256 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc and the Git blob identities of wheel_detail_vehicle.py, wheel_detail.py, lod_policy.py, request and uv_repair.py. First serial unmodified Blender 5.3 RC export independently produced raw 4c78535189a486a40ac88f486a9dc98acf615b036a3a338f435e635245c64cbe; repair produced original locked pre-atlas ba668a529ae7e63e5c3a73277d265e53f07a65e97a6554abe3b303af74c58b2c (614960 bytes, 15116 triangles, zero remaining degenerate UV triangles). Four additional fixed exports retained identical masked raw/repaired layouts. A 32-combination component search reproduced the common trial raw 2067a96b94364be2807db655a12cea9727dcb4d737603e9d3b30e76bd9254095 and repaired 4ecd9cd107807c1800a49f7d45ee40de8e04491282abb6f6f4732e6e74e5f110. The four SideSkirt_L values in the CI receipt reproduced its initial raw 16f185734a979ec8c8745c99aca22627bd952f4d1ad10464748bd944ef173d00 and repaired 22dd6ed3e2a2df72489baed12e38eccbfa50c513e94090e46fde13fbb450da40. Raw masked layout 6635548289c90056133127785a936456e4693d417d0e47cfca484295054229c5; repaired masked layout df9849423753bc9ebf060038b256614e6959e63be42bde3575c24bf52d044a0d.

The new recovery authenticates either CI raw/repaired pair, restores 24 or 28 observed raw words to the independently exported witness, and checks complete raw/repaired hashes before including that observation in the existing provenance gate. Local tests on three real raw inputs reproduced identical pre-atlas bytes; rejected tampered/unknown input and refused overwrite. Local inspection used the older supplied snapshot; current native CI must still pass. No GLB uploaded. Final LOD0 SHA-256, native/capture gates, unchanged lock, nine durable private deposits, human review and publication restrictions remain mandatory. Historical nine identities across different runs are not a simultaneous PASS.


## GT LOD1 archived native observation (2026-12-08)

CI 48150143747 at e2d2059 passed all six 2012/Endurance locked GLBs (Endurance LOD1 recovered; LOD0 direct match) and GT LOD0/2; GT LOD1 alone failed, current e5379678623bda8e2da9532e4cf56726fa419efe86feec124b2245909b959a8d. Contracts 48150143783 passed 267 tests including vault fixtures and Endurance LOD0 witness test. The GT LOD1 trial pool varied only four Taillight_R words, 22 searches found no match.

Downloaded diagnostic ZIPs 16181987371, 16133732698 and 16212009887, verified CRC and full SHA-256 respectively 2e544f668ae9de31955cc8af49cc65293261e479f51d766943197f8f0dfa1e48, fc693db5e9ad36746ab334f961f6bc92c03197a4444f62d2e09db09f003feb91 and 721fb93fe90f759f895fcd2a3aa948c444327605dcf689e82b2fa00e5f6c0277. No GLBs in these ZIPs. The actual original GT raw 9ce8c61298029cfbf85947c4548c5050c2b338830704bbafb438a5de84fd4f34 and repaired 8b0d1bca5805994d3d9121643dd5b10d8665a910e64cd611b564cc459fe80fdd were observed in two earlier runs (direct in 48088599595 and default-b in 47977774003). Complete raw UV differences: four Mirror_L words against default trial, eight Mirror_L/Taillight_R against serial trial, sixteen words against older original (also Mirror_R/WingSupport_R). JSON, positions, normals and indices unchanged; maximum UV delta 2.9802322387695312e-8.

Rehydrate only the separately observed historical native export from authenticated known raw/repaired pairs, check all changed words and full raw/repaired hashes, include that actual observation in existing independent provenance and native requalification gates. No generator, lock or search-budget change. New test and native CI NOT_RUN until measured. No authorized persistent owner-local vault receipt; nine historical hashes across separate runs do not establish nine simultaneous private deposits. No publication, merge, GE-01 or changes to other PRs.

### Independent local GT1 confirmation and expanded authenticated observations

The subsequent local Python investigation independently verified pinned Blender archive SHA-256 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc and current Git blobs of schema-7 generator, wheel layout, LOD policy, GT request, UV repair, material factory and normal detail. Five fixed serial/default exports shared the masked raw layout e99453cb9130c414449e7bf3ec15139120d6f7f040df46b4048368e2da8a7a00. With four historically observed target groups fixed, search of remaining observed local component vectors matched the original raw SHA-256 9ce8c61298029cfbf85947c4548c5050c2b338830704bbafb438a5de84fd4f34 at trial 48 of 864. Repair produced exact original pre-atlas 8b0d1bca5805994d3d9121643dd5b10d8665a910e64cd611b564cc459fe80fdd, 361928 bytes, 8168 triangles, 140 repaired degenerate UV triangles, zero remaining; valid UVs and corner geometry EXACT. Local validate_glb was the older bundled snapshot; current native validation remains required.

Additional verified GT diagnostic receipts: 16195938852 SHA-256 1a9c1cb97b3462b9de3bdabf0d98b91100fcbf38f6fc6177adf5cc4e396b4d78; 16205536944 SHA-256 6e1adff83e18f2c96a24296a0bb98f8009cd159353be579802cb2a7d0458ca84; 16189374464 SHA-256 5e59c305361cfcc42d0f8b2371e9f94dc7fef06156ac52ea942a859e0aed55a0. Raw deltas preserve JSON, POSITION, NORMAL and indices; every altered word is documented. All six alternate historical raw/repaired SHA pairs (including the older four-group observation) were reconstructed from the local exact raw and repaired to their independently recorded hashes. Five were also explicitly inverted back to the exact raw in local tests. Add only the three missing authenticated variants (Tail, Right, Wing) to the concurrently integrated GT recovery, preserve its existing three variants and direct witness. Regression fixture covers seven known raw inputs. Unknown variants remain blocked; final native identity, captures, human review and nine durable private deposits still required. No assets published.

## 2012 LOD0 independently reproduced raw archival witness (2026-12-08)

CI 48166086732 (eb44208): GT and Endurance all six final locked GLBs passed; 2012 LOD1 archival exact recovery and LOD2 passed; 2012 LOD0 alone failed (fcadca6e893fa90f60238107473663842aa43c777ef30c5520b204aebd9a7a38). Contracts 48166086726 passed 268 tests. Current steering qualification preserved zero pixels outside steering contribution. Current source f6210874c7dd468efeb3e8e0855e1ee74b99aef08b43afebe60f49b20805a645, corrected copy 6be960ef2b3cefe104decd68e7848f8cff8d133aa163919580706b1111734ffc, corrected repaired d7dc049e3f09270c8cb10da8814c5e73a625180ae86f8039bfd91de345762d61. Historical run 47890157754, job 146877937789: source 585108c1e31f2f9ac74abfcfa0fb832123a04374292d395aa97cbe12d557fffe, corrected copy 2eaad65189dc431ac93778962fcbbd695cb1fade98a82ea1c7b3f2b1d8d1e3d7, corrected repaired 49e76dfa6715aa147970b6504932b78b2099b66ec30933b983bb2361e303ed5a; final original lock 4407e3f10ebe4c35c6b7b432c7486264f24738fb1143c7d9943efec6a3096d63.

Local execution reconstructed and verified the pinned Blender archive SHA-256 03f596bfe6f0de401afaf41de394837ce82d059210cda87a05e73d059e5e3afc, verified the generator, layout, LOD policy, request and UV repair Git blob identities against eb44208. Four unmodified serial exports: first three produced the exact current raw SHA; fourth produced the historical raw SHA. Both GLBs 500316 bytes, 11804 triangles, 71 nodes, identical JSON and all non-UV bytes, masked raw SHA 1847a35873662c45887d06938753cd968025e3d0deccdb829e1d73699f8e430c. Exact delta: 94 observed UV float32 words in 24 runs across eight components. Independent local UV repair of the raw inputs: current 965dce50a0a65851c65f01a051fc4dfae47aae7defe3c7319a414bc6ab9, historical ef263f06b7d6331f135cde08ef73e7519535c36953b6844f94162f3bdc46b8a8, 84 collapsed triangles repaired, zero remaining, valid UVs and corner geometry EXACT. Four real raw inputs passed the reconstruction function, exact byte equality, source immutability, invalid mapping/unknown/tampered input rejection, exclusive creation and repair identity. Local inspect used older supplied validate_glb snapshot; native qualification on the current code remains mandatory.

Extend existing same-source 2012 recovery to LOD0 only when the final lock differs. Authenticate complete raw input and observed words, require exact archived raw hash, retain same-source uncorrected visual control and zero tolerance, rerun original steering splice, PBR, atlas, native import and captures. Also require the historical corrected copy and corrected repaired SHA-256 before accepting the final locked GLB. Do not modify generator, lock, other PRs or publish assets. The two known raw identities do not cover every possible floating-point variant. No final LOD0 native recovery or durable vault deposit has yet been demonstrated by this local experiment.
