# MOSAIC — Statistical Validation

All statistics recomputed from raw per-run observations (no summary-of-summary).
Primary analysis artifact: `benchmarks/results/analysis_c23456.json`
(+ `bootstrap_c1.json`). Methods follow EXPERIMENT_DESIGN §5.2 unless noted.

## C1 — primary (Exp H v2, paired by repeat block, n=5)
- Point (ratio-of-medians): adaptive 3.334 s / SSD 4.149 s = **0.804**.
- Paired-block bootstrap (10,000 resamples of the 5 repeat indices jointly,
  seed 20261212, percentile 95% CI): **[0.646, 0.952]** — upper <1.00 ✓.
- Unpaired sensitivity CI: [0.550, 0.952].
- Median paired ratio 0.719; all five paired ratios <1
  (0.646, 0.952, 0.693, 0.776, 0.719).
- Wilcoxon signed-rank exact two-sided p=0.0625 (n=5 floor; one-sided 0.031).
- Caveat: with n=5 the bootstrap distribution is discrete; CI upper is
  bounded by the largest paired ratio (0.952). Formal criterion met;
  evidentiary weight is moderate, not strong. H2-low (design scale,
  constant 35%): adaptive/SSD = 12.567/16.627 = 0.756 (n=5, all match).
- v1 (buggy controller) for contrast: 1.105×, CI [1.046, 1.209] — FAIL.

## C2 — stable/ample (Exp A)
RAM-only median wall 10.35 s; adaptive 12.76 s; **ratio 1.233 > 1.05 → FAIL (v1.0 driver)**. V1.1 driver (demoted-set cache, commit 38ada86) re-measures **0.999x (c2fix_ample_20261213_123634.json) PASS** (reps5 randomized, same protocol) — improvement recorded, v1.0 verdict preserved historically.
Cause: tiered-decode snapshot/materialization overhead applies even when
nothing is demoted (decision compute itself is 0.006% — see C4). Exp C
Exp C per-budget (not pooled): @100% 1.031/1.231/0.705 (2048 n=3 anomaly, not interpreted); @50% 0.981/1.421/1.592 — tight-budget tax grows with context.

## C3 — stable/tight (Exp A)
@50%: adaptive 17.38 s vs best compliant static INT8 19.56 s → **0.889× PASS**.
@25%: adaptive 21.80 s vs SSD 30.32 s → **0.719× PASS**.
(Compliance = accounted_peak ≤ budget in all runs of that cell.)

## C4 — overhead
Decision-compute (ranking) fraction of e2e, Exp A adaptive: median
0.0057%, max 0.021% → compute leg ≤2% **PASS**.
Per-decision p95: **not recorded** (CSV carries sum+count only) → PARTIAL.
Data-movement time is excluded from C4 by the instrumented definition and
reported separately (H v2 place share 34.7% of makespan, mostly per-block
fsync SSD writes — an implementation/layout cost, not decision compute).

## C5 — budget compliance
Exp A adaptive peaks == budgets exactly (7.37/14.75/29.49 MB at 25/50/100%,
5/5 runs each; 0 runs >budget+1 block). Exp B series: 0.0% of 640 samples/rep
above budget+1 block (adaptive, 5 reps); time-to-replan 0 tokens.
Zero token-id loss in all runs (recompute validity exercised in H/B).
**PASS** on A/B/H/I evidence (I rerun2 peaks <= budget, auditor-verified).

## C6 — correctness
Lossless (adaptive/SSD/zlib/RAM): argmax match 100% in every recorded run
(H 64/64 ×70, A/B/C gen128 full, Exp B/C full); logit max-diff vs RAM
reference = **0.0** in A and B CSVs (bit-exact same-engine paths).
G restore probes: logit diff 0.0 for SSD/zlib at all L≤1024.
**PASS.**

## C7 — INT8 quality (teacher-forced, §4.3)
Gutenberg #1342 (sha 81300b79…), 2048 eval ids (sha 7399bf8f…), span 256:
RAM PPL 645.0343 · INT8 646.1364 (**Δ+0.171% ≤2% PASS**) · FP16 +0.519% ·
zlib/SSD +0.000% (exact controls). Argmax-vs-RAM: INT8 242/256 (94.5%),
FP16 246/256 (96.1%) — both **<98% FAIL**. Verdict: **FAIL** (transparency
refuted). Deterministic: rerun-verified identical (asserted in script).

## C8 — held-out cost model (Exp J)
Frozen params sha256 in exp_j_180745.json (fit on even L + block64 cells,
evaluated untouched on odd L/block48/96): SSD MAPE 18.5% bias −18.5% (n=5,
PASS≤25% MAPE, FAIL bias), INT8 26.6% / +22.7% (FAIL>20%), FP16 3.3%/+0.2%,
zlib 3.2%/+1.4%, recompute 12.5%/−0.4% (n=3). Cheapest-action agreement
1.00 (3/3 L cells). Predicted crossover: none; measured: none (≤2048).
**C8 FAIL** overall (two sub-criteria); no op breaches the >30%
mechanism-refutation line. Residual pattern: per-byte models underpredict
at unseen block sizes (missing per-block-call term) — documented, not patched
post-hoc into the frozen model.

## C9/C10
C9 PASS vs lossless oracle (labelled estimate): per-phase best lossless
static with free switching, median oracle 2.996 s vs adaptive 3.334 s =
1.113x <=1.15 (method in analysis_c9_c8v2.json; aggregate switch sums, not
per-switch records). Vs any-policy oracle (incl. RAM/INT8): 2.154x FAIL —
reported alongside, not hidden. C8 v2 refit (same held-out cells, calibration
only): ssd/recompute unchanged (form already had per-block/quadratic terms);
int8/fp16/zlib v2 not refittable from stored calibration (rows not persisted
in exp_j json) — re-measurement queued post-queue.
C10 PASS (corrected Exp I rerun exp_i_20261212_224405, reps 5): N=2 tight
(50%) adaptive 5.647 s vs static SSD 7.504 s = 0.753x; N=4 tight 10.676 vs
15.488 s = 0.689x; peaks <= budget (auditor-verified). First Exp I run
crashed (restore bug) and its first rerun truncated final quanta (harness
bug); both fixed, truncated artifacts superseded and retained.

## Numerical reconciliation (audit items)
- Crossover L=64 replay/token: raw 0.009138 (summary corrected from 0.0115).
- Recompute restore share: raw median 90.2% (corrected from ~92%).
- SSD rates: stored Exp E/J rates supersede stdout-only 8.7/0.57 ns/B
  (those flags remain in BENCHMARK_RESULTS history).
- Every ratio in PAPER_DRAFT.md traces to the artifacts above.
