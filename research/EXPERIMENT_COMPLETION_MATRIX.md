# MOSAIC — Experiment Completion Matrix (criterion → evidence)

Preregistration: `research/EXPERIMENT_DESIGN.md`. Audit baseline:
`FINAL_RESEARCH_AUDIT.md`. All paths relative to repo root. "Command" =
exact reproducible entry point (run sequentially, never concurrently).

| Crit | Preregistered requirement | Protocol | Existing evidence (raw) | Missing | Command | Status |
|---|---|---|---|---|---|---|
| C1 | Adaptive ≥10% < best lossless-compliant static; median ratio ≤0.90 AND bootstrap CI upper <1.00 | H §7 | workload_shift_v2 (35 rows, 64/64), bootstrap_c1.json CI [0.646,0.952], H2-low (12.57 vs SSD 16.63) | — (H2-shift complete: 0.668x) | exp_h2.py --trace shift | **PASS** (n=5 caveat) |
| C2 | Stable/ample ≤1.05× RAM-only (+C4) | A-ample, C | exp_A (ample adaptive 12.76 vs RAM 10.35 = 1.233×) | — | exp_abc.py --exp A | **FAIL** |
| C3 | Stable/tight ≤1.10× best compliant static | A-tight, C-long | exp_A 50%: 0.889×, 25%: 0.719×; exp_C all lengths | — | exp_abc.py --exp A/C | **PASS** |
| C4 | Controller ≤2% e2e AND per-decision p95 ≤5 ms | all primary | decision_compute instrumented: A median 0.0057%, max 0.021% | per-decision p95 not recorded | (in A/B/C runs) | **PARTIAL** |
| C5 | Accounted ≤budget+1blk @≥99% points, never >+2blk; zero token loss | B,H,I | A peaks == budgets exactly; B series 0.0% >budget+1blk (analysis_c23456.json) | — (C10 assessed from rerun) | analysis_c23456.py | **PASS** (A/B/H evidence) |
| C6 | Lossless argmax 100% AND logit max-diff ≤1e-3 | gates+F+G+H | A/B/C CSVs logit_maxdiff=0.0 lossless; H 64/64 all runs; G2 logitdiff 0.0 all methods | — | exp_abc.py, exp_g2.py | **PASS** |
| C7 | INT8 argmax ≥98% AND ΔPPL ≤+2% | F §4.3 | exp_f_ppl_175541: ΔPPL +0.171% pass; argmax-vs-RAM 242/256=94.5% fail | none (verdict final) | exp_f_ppl.py | **FAIL** |
| C8 | Held-out MAPE ≤20/25/20%, bias ±10%, agreement ≥80% | J | exp_j_180745: MAPE/bias/agreement 1.00/crossover none predicted=measured | none (verdict final) | exp_j_mape.py | **FAIL** (int8 MAPE, ssd/int8 bias) |
| C9 | Oracle regret ≤1.15× | H | analysis_c9_c8v2.json: lossless oracle 2.996s -> 1.113x PASS; any-policy oracle 1.548s -> 2.154x FAIL (both labelled estimates) | — | analysis_c9_c8v2.py | **PASS (lossless oracle)** |
| C10 | 2-ctx adaptive ≤1.00× best static + C5 | I | exp_i rerun2: N2 tight 0.753x, peaks <= budget | — | exp_i_conc.py | **PASS** |

## Experiment-level status
- **A DONE** (budgets 100/50/25%, gen128, block64, 6 policies, reps5; static_recompute arm infeasible at gen128 — reduced cell script retained).
- **B DONE** (primary trace 100→25% @gen64; other traces script-supported, not run).
- **C DONE with deviations** (128+64 / 512+128 reps5; 2048+128 reps3; 4096 infeasible at ctx cap 4096).
- **D PARTIAL** (block-size sweep via ablations in H context; standalone protocol not run).
- **E DONE** (36 cells; warm/direct-ish/cold-ish × layouts × orders).
- **F DONE** (PPL §4.3 + codec restore/ratio via G/J; zlib-1/group-64/int8+zlib combo arms not swept).
- **G DONE ≤1024 + G2 rerun DONE ≤2048** (exp_g2_20261212_213540; first G2 save crashed, script fixed).
- **H DONE** reduced (v1/v2) + H2-low DONE + H2-shift DONE (adaptive/SSD 0.668x).
- **I DONE (corrected rerun)** exp_i_20261212_224405; first run crashed (restore bug), second truncated quanta (superseded).
- **J DONE** (C8 FAIL recorded above).

## Numerical discrepancies (audit §2 + remediation)
All reconciled in BENCHMARK_RESULTS.md / STATISTICAL_VALIDATION.md:
crossover L64 cell 0.009138 (corrected), restore share 90.2% (corrected),
SSD ns/B + zlib 0.93× traceability (stdout/rerun only — superseded by
stored Exp E/J rates where applicable; flagged wherever cited).
