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

## Directed results and hybrid diagonal-flip experiment
CI 46720153572 at 70edf61ea7d9ec681e2c29716333912e7d918097: native strict FAIL for all six
cases; 168 contracts PASS (46720153600). Directed verified 29/464 vs
17/464 strict, repaired 22 stock-invalid targets vs 12. Still insufficient.
GT LOD2 stock bad count is 151 under this probe (UV or geometric), not
149 UV-only. No 520-target recovery claim.

Research: meshoptimizer's attribute-aware simplification and seam locks
(https://github.com/zeux/meshoptimizer/blob/master/README.md and
https://github.com/zeux/meshoptimizer/blob/master/src/meshoptimizer.h)
describe a relevant alternative; no external code/dependency imported.
Our next independent prototype retains valid stock indices only after
structural validation; for invalid UV triangles it attempts a local
diagonal flip, keeping the exact stock triangle count and referenced rows.
Reject boundary edges, duplicate diagonals, inconsistent winding,
nonmanifold topology, geometric degeneracy, normal deviation, UV0/UV2
area/sign defects, and patch signed area changes. Never delete a triangle
to repair UV. Compare stock boundary and Euler characteristic after each
flip; no claim of matching original authored topology or global overlap.
Fallback is the previously verified Directed plan. Native verify each
proposed level with the existing exact readback checks, retain both
baseline alternatives and separate hybrid failure/inconclusive status.
Record method counts and specific flip blockers. No promotion; no change
to strict legacy gate, assets, version, Next-Gen or game. No native
hybrid results at commit.
