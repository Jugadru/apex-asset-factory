# UV Guard — experimental real-vehicle feasibility, v0.3.0.3B

Based on the local index-only prototype, now isolated in the existing six-case native regression. Do not confuse native verification of individual protected levels with a complete LOD chain or fleet homologation.

GLTFState reads the exact candidate PBR GLB without editor packing; generate_lods(20,0,[]) supplies each unique surface's stock targets and distance keys. For every target, attempt conservative interior edge collapse on the original arrays with both UV channels if present. Lock indexed boundary/seam rows, retain topology and orientation, reject zero UV area and geometric degeneracy; explicit work budget 256 collapses / 4096 attempts per target. An odd target difference or a blocked seam is reported, not bypassed. Native test packs each successful candidate level independently, compares all base arrays and material to identical no-LOD control, reads actual index bytes and checks triangle count, distance and UV/geometry again. The diagnostic preserves input GLB hashes, reports all attempted/blocked targets and reasons, and never changes the historical strict gate.

The 520 historical target remains mandatory; this experiment measures only the currently generated stock targets (unique resources, not per-instance counts). It cannot claim restored missing levels, all-at-once multi-level consistency, UV2 overlap, full visual equivalence, calibrated geometry error, performance or Next-Gen coverage. No source asset, legacy generator, importer or production pipeline changes. Keep UV0 crossover experiment from preceding commit. No promotion. Native results NOT_RUN at commit.

## Native results and directed-destination experiment
CI 46718644816 at 02dfbabaa06fd2e755957ace287f2ee5a7237e19: all six strict legacy
cases FAIL. 166 contracts PASS (46718644973). Existing UV Guard native
verification per case: 4/93, 0/65, 0/45, 7/105, 1/53, 5/103;
17/464 stock targets overall, of which 12 repaired a stock-invalid
target. 203 stock targets had no zero-area UV/geometry under the probe,
261 were invalid; 249 invalid targets remain unrecovered by strict Guard.
No inference of production quality from the 203 clean targets.
The Endurance LOD0 crossover reproduced the reference PNG from 28
changed UV rows (4 default pixels to zero); 2012 LOD0 from 90 rows
(1 pixel to zero); LOD1 already equal in this run (92 changed rows).
Full-detail comparison exact for these three. Original strict gate FAIL.

New opt-in directed destination variant: remove only unprotected interior
vertices; permit an existing locked row as the destination. No position,
normal, UV or other attribute changes. Preserve every original referenced
locked row, exact boundary edge set, Euler characteristic, link condition,
winding, UV area/sign and geometric checks. No budget increase, no
boundary edge collapse, no seam removal. Compare strict and directed
on the SAME full stock target matrix; verify each proposed level natively
against unchanged arrays, material, distance and indices. Keep baseline
report and separate alternative accounting, including repaired stock-invalid
targets and actual locked-destination collapses. A star-shaped planar
fixture distinguishes the directed mode; duplicate-position interior
row remains protected. This is still diagnostic, not a complete LOD
chain or proof of global UV overlap, surface fidelity or 520 targets.
New native result NOT_RUN. No gate/version/asset change.
