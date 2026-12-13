# MOSAIC — Final Research Report (consolidated)

Question: can an online cost-aware controller beat static KV-tier policies
under shifting memory pressure on CPU-only inference? (See
research/EXPERIMENT_DESIGN.md C1-C10, preregistered thresholds unchanged.)

Findings (all traced to stored artifacts; see FINAL_BENCHMARK_REPORT.md):
- C1 PASS (formal, n=5): adaptive vs lossless-SSD paired ratio 0.80x,
  bootstrap 95% CI [0.646, 0.952] (bootstrap_c1.json).
- C2: v1.0 driver FAIL 1.233x preserved; v1.1 demoted-set-cache driver
  PASS 0.999x (c2fix_ample_20261213_123634.json; profiled cause: per-step
  get_meta queries 0.82s -> 0.00s).
- C3/C5/C6 PASS (token-exact lossless paths; SSD crc rejection).
- C4 PASS instrumented: p95 0.44ms/call, 10.4us/decision, 0.061% wall
  (probe_c4_20261213_122726.json).
- C7 FAIL: INT8 argmax agreement 94.5% (242/256 class) <98%; selective
  v1+v2 hybrids peak 249/256 — closed negative.
- C8 FAIL: held-out MAPE int8 26.6% >20% (exp_j); v2/v3 refits worse —
  closed negative; v1 per-byte model retained.
- C9 PASS vs lossless oracle EST 1.11x; FAIL vs any-policy EST 2.15x.
- C10 PASS (corrected Exp I rerun3): 0.753x N=2 tight.
- Cross-model (labelled, n=1): 1.7B tight-budget adaptive 83.7s vs
  static-SSD 114.5s, tokens identical to RAM ref (exp_17b_subset_*).
- Recompute never wins at L<=2048 (54-190x vs SSD restore, Exp G2).

Verdict: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.
Limitations: single machine/model class, n=5, macOS-only, repetitive
greedy workloads weaken lossy-tier evidence. Novelty: broad combination
is prior art (KVPR/MTDS/EVICPRESS/...); claim is the measured CPU-only
adaptive controller regime + negative results delineating it.
