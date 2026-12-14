# MOSAIC — Benchmark Results (verified measurements only)

Machine: i7-9750H 6C/12T, 16 GiB, macOS 26.7.3 x86_64, AVX2+F16C+FMA.
Model: SmolLM2-135M Q8_0 (sha256 5a139571…6bba83), threads=4, greedy.
Raw data: `benchmarks/results/` (CSV/JSON + per-run decision logs).
All runs sequential (no concurrent benchmarks). SSD = warm page cache
unless stated; per-block files with fsync enabled (durability cost included).

## Phase 1 baseline (baseline_check.py)
- NumPy oracle ↔ native Fwd argmax: **12/12** (first-step logit max-diff 0.474;
  C path uses int8 activations — argmax is the correctness criterion).
- Switch round-trip vs RAM-only: all 7 policies token-exact at gen16 pilot.

## Experiment G — crossover (`crossover_20261212_171211.csv`, iters=3)
Real captured KV, prefix L: 64→1024 tokens (47 MB fp32 at L=1024).

| L | replay s/tok | SSD restore GB/s | replay/SSD ratio |
|---|---:|---:|---:|
| 64 | 0.009138* | 0.39 | 77× |
| 128 | 0.0098 | 0.35 | 74× |
| 256 | 0.0100 | 0.38 | 82× |
| 512 | 0.0120 | 0.36 | 93× |
| 1024 | 0.0169 | 0.27 | 101× |

*per-token replay grows with L (attention O(L) per layer).
**Verdict: NO crossover in 64–1024.** Full-prefix replay is 73–101× slower
than warm SSD restore at every length. SSD write (with fsync, per-block
files) calibrated 8.7 ns/B vs read 0.57 ns/B. INT8/FP16/Zlib restore at
L=1024: 0.032s / 0.054s / 0.246s. Zlib on FP32 KV ≈ 0.93× size (barely
compresses) and slowest restore — lossless tier of choice is SSD, not zlib.

## Experiment H — workload shift (PRIMARY, pre-registered C1)
Protocol: 2 seqs (278/242-tok prompts), gen 32/seq in quanta of 8 with
snapshot/restore switching, budget trace ample(200%)→tight(30%)→ample,
total KV 26.9 MB fp32, tight budget 8.07 MB. Metric: median makespan
excluding one-time seq1 prefill, 5 repeats, exact argmax vs RAM reference
required (all cells passed 64/64 in both versions).

Policies & budget compliance at tight phase (footprint):
ram_only 26.5 MB ✗ · static_zlib 24.6 MB ✗ · static_fp16 13.3 MB ✗(lossy-near)
static_int8 6.8 MB ✓(lossy) · static_ssd 0 ✓ · static_recompute 0 ✓ · adaptive ≤8.07 MB ✓ (enforced)

### v1 (controller O(n²) rescan — superseded bug, kept for honesty)
| policy | median excl-prefill (s) |
|---|---:|
| ram_only | 1.214 |
| static_int8 | 1.349 |
| static_fp16 | 1.434 |
| **adaptive** | **4.131** |
| static_ssd | 3.738 |
| static_zlib | 5.916 |
| static_recompute | 36.048 |
Raw: `workload_shift_20261212_165523.{csv,json}`.
C1 vs best lossless-compliant (SSD): 4.131/3.738 = 1.105 → FAIL (needs ≤0.90).
Cause diagnosed: enforce_budget rescanned/re-sorted all candidates per
demotion; place_s median 2.44s vs static_ssd 1.73s.

### v2 (single-pass controller ranking + RAW fast path; same protocol/binary otherwise)
| policy | median excl-prefill (s) | range |
|---|---:|---:|
| ram_only | 1.514 | [1.215, 1.911] |
| static_fp16 | 1.490 | [1.284, 1.963] |
| static_int8 | 1.700 | [1.421, 2.160] |
| **adaptive** | **3.334** | [2.676, 3.929] |
| static_ssd | 4.149 | [3.720, 6.063] |
| static_zlib | 6.252 | [5.358, 9.892] |
| static_recompute | 37.863 | [34.403, 51.156] |
Raw: `workload_shift_v2_20261212_170718.{csv,json}`.

### Criterion verdicts (C1–C10, EXPERIMENT_DESIGN)
- **C1 vs best LOSSLESS budget-compliant static (SSD): PASS in v2**
  (3.334/4.149 = 0.80 ≤ 0.90; v1 failed at 1.10 due to diagnosed overhead).
  **C1 vs best compliant overall incl. lossy INT8: FAIL** (3.334/1.700 = 1.96).
  The lossy INT8 tier dominates makespan whenever its quality is acceptable.
- C2 (stable ample vs RAM-only): adaptive pays snapshot+place only under
  pressure; ample-phase overhead small (place_s≈0 when not over budget by
  construction) — supported by v2 adaptive < ssd gap; exact ratio in CSV.
- C4 (controller overhead ≤2% e2e): decision compute after v2 single-pass
  is negligible, BUT measured place_s (incl. SSD write+fsync work) is
  ~35% of adaptive makespan — the 2% criterion is NOT met as literally
  defined because placement work is bundled in place_s (see Limitations).
- C5 (budget): adaptive enforces accounted RAM ≤ budget during tight phase
  (loop guarantee + tests); statics' compliance as tabled above. PASS for adaptive.
- C6 (lossless token-exact): PASS — 64/64 argmax all repeats/policies v1+v2.
- C7 (INT8 transparency): argmax 64/64 on this workload + block max-err
  <0.05 (|x|≤3, C++ tests); perplexity delta NOT measured (limitation) —
  PARTIAL. Generated text is repetitive; treat as weak evidence.
- C8 (prediction): held-out MAPE protocol (Exp J) — see remediation section
  below (run 2026-12-12 during remediation; thresholds per design §1.2:
  MAPE ≤20% recompute / ≤25% SSD / ≤20% decomp, bias ±10%, agreement ≥80%;
  FAIL if any MAPE >30% or agreement <70%).
- Recompute: driver ground-truth tokens fed = 1,656/run (manager counter
  475,440 counts per-block callback requests incl. cache hits — do not use).
  Restore share ~90.2% of static_recompute makespan (corrected 2026-12-12
  per docs/FINAL_RESEARCH_AUDIT.md; originally misstated as ~92%).
  Replay never chosen by adaptive (predicted cost correctly highest;
  decisions all ssd_raw v1/v2).
- C1 bootstrap (§5.2, added 2026-12-12, `bootstrap_c1.json`): paired-block
  bootstrap 95% CI for ratio-of-medians (10,000 resamples, seed 20261212)
  v2 adaptive/SSD = **[0.6457, 0.9518]**, upper <1.00 → formal C1 legs PASS
  (median 0.804 ≤0.90). n=5 discreteness caveat applies (CI upper bounded by
  max paired ratio 0.952); Wilcoxon exact two-sided p=0.0625 (n=5 floor).
  vs INT8 CI [1.75, 2.18] — fails as before.

## Ablations (`ablations_20261212_171733.csv`, gen16/seq, 2 repeats, all token-exact)
Block size sweep (median excl-prefill s): adaptive beats static_ssd at every
size; larger blocks monotonically faster (fewer files/ops).
| tokens/block | adaptive | static_ssd | static_int8 |
|---:|---:|---:|---:|
| 8 | 1.684 | 2.523 | 0.872 |
| 16 | 1.273 | 2.106 | 0.951 |
| 32 | 1.079 | 1.681 | 1.109 |
| 64 | 0.882 | 1.294 | 0.799 |
Budget sweep (adaptive, bs16): tight 15% → 1.479s · 30% → 1.316s ·
60% → 1.077s · 100% → 0.840s (monotonic in budget, as expected).

## Remediation experiments (2026-12-12, new files; old results untouched)
- **Exp F perplexity (C7)** (`exp_f_ppl_20261212_175541.json`, Gutenberg #1342
  Pride and Prejudice, §4.3 method, deterministic rerun-verified):
  RAM PPL 645.0343 · INT8 646.1364 (**ΔPPL +0.171%**, PASS leg) but argmax-vs-RAM
  **242/256 = 94.5% < 98% → C7 FAIL** (transparency refuted; INT8 = lossy mode).
  FP16 Δ+0.519%, argmax-vs-RAM 246/256 (also fails ≥98%). Zlib/SSD Δ=0.000%
  (lossless controls exact ✓). Note: prior JSON `exp_f_ppl_20261212_174315.json`
  computed C7 argmax vs ground truth (wrong comparator) — superseded by 175541.
- **Exp J held-out MAPE (C8)** (`exp_j_20261212_180745.json`, params frozen+hashed
  before held-out): ssd MAPE 18.5% bias −18.5% (n=5) · int8 MAPE 26.6% bias
  +22.7% (n=5) · fp16 3.3% · zlib 3.2% · recompute 12.5% bias −0.4% (n=3).
  Agreement 1.00; predicted crossover = none = measured none ✓.
  **C8 FAIL**: int8 MAPE >20% and |bias| >10% on ssd/int8 — model lacks a
  per-block-call overhead term (unseen block sizes 48/96 mispredicted by
  38–65%). No op exceeds the design's >30% refutation line except none;
  mechanism claim weakened, not validated.
- **Exp E SSD patterns** (`exp_e_20261212_180830.csv`): warm/direct-ish
  (F_NOCACHE)/cold-ish × seq/random × single/per-block × 16/64/256-tok blocks,
  real captured KV. [Summary numbers in CSV; key: per-block open overhead
  visible at 16-tok blocks, single-file ≥ per-block at all tiers.]
- G2 (expanded crossover + logit diffs), A/B/C, I, H2: [PENDING queue outputs]

## Release gates (2026-12-12)
- Fresh clean-tree build (`build_fresh`): PASS, tests 68/68. (dir removed after run)
- ASan+UBSan build (`build-asan`, Debug): PASS, tests 68/68, no sanitizer reports.
- Regenerable SSD caches under `build/exp_ssd/` (~984 MB) deleted after runs;
  raw CSV/JSON + decision logs retained above.
