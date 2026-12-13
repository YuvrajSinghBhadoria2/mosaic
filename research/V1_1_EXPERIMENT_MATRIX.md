# MOSAIC v1.1 — Experiment Matrix (post-freeze additions only)

Frozen v1.0 evidence is untouched (tag `mosaic-v1.0`, commit 144094b).
All v1.1 work is on branch `research/v1.1-improvements` with new artifacts.

| Item | Protocol source | Executed | Raw output | Verdict |
|---|---|---|---|---|
| C9 oracle | DESIGN §5.3 | analysis of H v2 aggregates (labelled estimate) | analysis_c9_c8v2.json | PASS vs lossless oracle (1.113x); FAIL vs any-policy (2.154x) |
| Exp D subset | DESIGN §2-D (subset) | blocks {16,64,256}×budgets{50,25}%×{adaptive,SSD}, prompt1024+gen128, tiered decode, reps5 | exp_d_20261213_100940 | adaptive < SSD all cells; recompute arm infeasible (documented) |
| Exp B traces 2-3 | DESIGN §2-B | 25→100, 50→15 @gen64, reps5 | exp_B2_25to100_*, exp_B2_50to15_* | adaptive beats SSD/zlib; ≈INT8 @50→15 (16.22 vs 16.83) |
| Exp C8 v2 model | DESIGN §2-J follow-up | recalibration re-measure + refit, same held-out cells | exp_j_v2_20261213_104438 | REJECTED (worse MAPE int8/zlib); C8 stays FAIL |
| Selective quant (C7 inv.) | DESIGN §4.3 method | K-only/V-only/half-block INT8 arms, same span | exp_f_selective_20261213_101411 | all FAIL C7 (best 249/256) |
| 1.7B probe | feasibility only | prompt512+gen32, ram vs adaptive, 1 run each | exp_17b_probe_20261213_103935 | feasible; full subset not run |
| Exp I figures | DESIGN §2-I | fig09 from corrected rerun2 | exp_i_20261212_224405 → fig09_concurrency | C10 PASS |

Deviations (all logged in-artifact): D subset (blocks/policies/recompute arm),
B2 = the two secondary traces only, 1.7B = probe not cell, C9 = estimate from
aggregates (per-switch records not stored), C8v2 recalibration re-measured
(original rows not persisted). No v1.0 artifact modified.
