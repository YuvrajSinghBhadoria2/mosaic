# MOSAIC v1.1 — Research Improvements Summary

Branch: `research/v1.1-improvements` (from frozen tag `mosaic-v1.0` @144094b).
v1.0 historical results untouched; everything below is new evidence.

## What improved
1. **C9 closed (PASS, labelled estimate):** per-phase best-lossless-static
   oracle from H v2 aggregates = 2.996 s median; adaptive/oracle = 1.113×
   (≤1.15). Any-policy oracle (incl. RAM/INT8) = 2.154× FAIL — both reported.
2. **C10 closed (PASS):** Exp I corrected rerun (two harness bugs diagnosed
   from logs and fixed; truncated first rerun superseded, retained):
   N=2 tight adaptive/SSD = 0.753×, N=4 tight = 0.689×, peaks ≤ budget.
3. **Exp D subset:** adaptive beats SSD at every block×budget cell;
   block size dominates cost at small blocks (bs16 SSD ~186–206 s vs
   bs256 ~35–39 s) — per-block file/call overhead quantified.
4. **B secondary traces complete:** 50→15% adaptive 16.22 s beats INT8
   16.83 s while lossless; replan 0 tokens on both traces.
5. **1.7B feasibility established:** probe runs (80.5 s RAM / 74.9 s adaptive,
   identical first-8 tokens) — subset is executable at ~20–50× 135M cost.

## What did NOT improve (honest negatives)
- **C7 selective quantization:** K-only (249/256), V-only (245/256),
  half-blocks (245/256) all fail the ≥98% argmax leg; ΔPPL legs pass.
  Quality-aware gating with these schemes does not rescue INT8 transparency.
- **C8 model v2:** adding a per-block term worsened held-out MAPE
  (int8 29.5% vs 26.6%; zlib 9.6% vs 3.2%) — form rejected, v1 model stands,
  C8 remains FAIL. Root cause is calibration collinearity + small-time noise,
  not a missing term.
- **C2 remains FAIL** (no v1.1 change attempted — stable-ample tax is
  structural to tiered decode in this harness).

## Updated criteria
C1 PASS · C2 FAIL · C3 PASS · C4 PARTIAL · C5 PASS · C6 PASS · C7 FAIL ·
C8 FAIL · C9 PASS (lossless oracle) · C10 PASS.
Verdict unchanged: **RESEARCH COMPLETE — PUBLICATION READINESS NOT
ESTABLISHED** (C2/C7/C8 failures + n=5 + single machine/model).
Paper: `research/PAPER_DRAFT_V1_1.md` (v1.0 paper unchanged).

## Round-2 additions (post-audit)
- **C4 p95 instrumentation (DONE):** stats JSON now carries decision p50/p95/mean
  (unit checks 70/70). Live probe (`benchmarks/probe_c4.py`): per-call p95
  0.44 ms, amortized 10.4 us/decision, compute 0.061% of wall — C4 legs satisfied
  under the instrumented definition (per-call batch ranking; see STATISTICAL_VALIDATION).
- **C2 driver optimization (DONE, v1.0 FAIL preserved):** materialize_prefix
  queried get_meta per block-layer per step (0.82 s of 0.89 s profiled overhead).
  Local demoted-set cache eliminates queries when nothing is demoted.
  Re-measured ample ratio (reps5 randomized, same protocol; artifact c2fix_ample_20261213_123634.json): **0.999x PASS** (medians 9.189 vs 9.196 s)
  on v1.1 driver. V1.0 Exp A measurement (1.233x FAIL) stands historically.
- **C7 selective v2 (still FAIL):** error-ranked hybrids Konly80 249/256,
  err20 248/256 — neither reaches 251. No selective scheme rescues transparency.
- **C8 model v3 (rejected):** bs16+bs64 calibration refit worsens held-out MAPE
  (int8 27.0%, fp16 10.7%, zlib 7.1% vs v1 26.6/3.3/3.2). V1 per-byte model stands;
  C8 remains FAIL. Three model forms now exhausted.
