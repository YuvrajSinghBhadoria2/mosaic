# MOSAIC: Memory-Orchestrated System for Adaptive Inference on CPUs

**Status: complete draft with all measured results filled from raw artifacts
(`benchmarks/results/`). Criterion verdicts: C1 PASS (formal, n=5 caveat),
C2 FAIL, C3 PASS, C4 PARTIAL, C5 PASS, C6 PASS (lossless), C7 FAIL,
C8 FAIL, C9 NOT TESTED, C10 PASS (corrected Exp I rerun).
Publication readiness is assessed honestly in §14 — it is not claimed.**

## Abstract
We present MOSAIC, a CPU-native KV-cache memory orchestrator for LLM
inference on commodity laptops without GPUs. MOSAIC manages KV state in
blocks across four tiers — RAM, compressed RAM, NVMe SSD, and
dropped-with-valid-prefix-recompute — and selects placements online with an
EMA-calibrated cost model under a hard accounted RAM budget. On a 2017
Intel i7 (SmolLM2-135M, workload-shift protocol, 5 repeats), the adaptive
controller's median makespan is 3.33 s vs 4.15 s for the best lossless
budget-compliant static policy (SSD) — ratio 0.804, paired-bootstrap 95% CI
[0.646, 0.952] — but 1.96× slower than a static INT8 tier (1.70 s) whenever
lossy compression is acceptable. Prefix recomputation is 54–190x slower
than SSD restore at every measured prefix length (64-2048 tokens, G2 rerun):
no crossover exists on this hardware/stack.
INT8 KV quantization passes a perplexity-delta test (+0.171% $\le$  +2%) yet
fails argmax agreement (94.5% < 98%), so transparency is refuted. The
held-out cost model fails C8 (INT8 MAPE 26.6%, SSD bias −18.5%) while
correctly predicting cheapest actions (agreement 1.00) and the absence of
a crossover. We report these regimes, including a diagnosed-and-fixed
controller-overhead failure, as the durable contribution: a measured cost
structure for CPU-only KV management and the boundaries where adaptivity
wins, ties, or should not switch. Prior-art positioning is in §4: the
constituent techniques are established (KVPR, MTDS, EVICPRESS, Stream2LLM,
RDKV, …); our contribution is the continuously re-measured per-block
controller during single-stream CPU decode and its measured
crossover/amortization structure. MOSAIC is not claimed state-of-the-art.

## 1. Introduction
Single-stream CPU decode is memory-bound: batch-1 decoding streams the full
weight footprint per token, and the KV cache grows linearly with context
while competing with weights and the OS in a 16 GiB machine. Fixed KV
policies each lose somewhere: retain-everything violates any tight budget;
always-spill pays SSD latency for blocks that would never be evicted;
always-quantize taxes every step and risks quality; always-recompute
replays prefixes at ~10.5–29.9 ms/token (G2) on this hardware. Real workloads shift:
context lengths grow, concurrent sequences alternate, and available KV
budget changes mid-inference. The question MOSAIC tests is narrow and
falsifiable (pre-registered in `research/EXPERIMENT_DESIGN.md`):

> Under mid-inference budget shifts with two interleaved sequences, does a
> per-block controller choosing retain/compress/offload/recompute from
> *measured* costs complete the workload $\ge$ 10% faster than the best
> budget-compliant static policy, without violating the accounted budget,
> without changing lossless outputs, and with $\le$ 2% controller overhead?
> In stable ample conditions it must not be >5% slower than RAM-only.

Section 9–11 report the answers per criterion, including failures.

## 2. Problem formulation
Decode state: for sequence *s* at position *t*, KV per token is
`n_layers × kv_dim × 2 × 4B` bytes (46,080 B/token on SmolLM2-135M:
30 layers × 192 × 2 × 4). A *block* is (sequence, layer, token range);
default 64 tokens in the preregistered protocol (16 in early H runs,
swept in ablations). At any switch/decode quantum the runtime must leave
**accounted KV $\le$  budget**, where accounted KV = retained raw bytes +
compressed-stored bytes + token-id bytes (the flat pre-allocated ctx buffer
is constant across policies and excluded, per design §3.3; RSS is an
outcome, never the budget variable, because macOS compresses inactive
pages). Objective: minimize expected end-to-end makespan subject to
(1) accounted-RAM budget (hard), (2) lossless-path output identity
(argmax + logit equivalence for retain/SSD/zlib/recompute), (3) stability
(no oscillatory placement). Costs are all in seconds: restore costs
(storage read, decompression, replay) plus holding opportunity handled as
the budget constraint rather than a pseudo-latency (units discipline,
DECISIONS D4). Recomputation is valid only as *prefix replay* (§6.3):
KV at token *t* depends on the prefix through earlier layers, so isolated
middle blocks cannot be regenerated without replaying from a retained
prefix through the engine's own forward path.

## 3. System architecture
MOSAIC wraps the verified Torchless AVX2 engine (vendored with a minimal
additive KV-accessor patch; upstream untouched — Fig. 1, `arch_system`).
Single-sequence-per-context execution is orchestrated by a Python driver
sequence-switching via snapshot/restore through the C++17 core:
BlockManager (lifecycle, byte accounting, coarse-mutex thread safety;
sealed blocks immutable), four tiers (RAM; compressed RAM with Raw/Zlib
lossless, FP16 near-lossless, INT8 lossy codecs; SSD POSIX per-block files
with header+crc32 and optional fsync/F_NOCACHE; DROPPED with token ids
retained and a replay callback into a scratch ctx), CostModel
(EMA s/byte and s/token rates, online calibration), AdaptiveController
(greedy min predicted-restore-cost per byte freed, min-residency
hysteresis, lossless-first, decision CSV log), PressureMonitor
(macOS host_statistics64; Linux /proc/meminfo), HwInfo (cpuid/sysctl
runtime detection — AVX2 path gated, never assumed). Two decode regimes
are exercised: *switching* (dormant blocks placed at switch-out,
restored at switch-in — one-shot costs) and *tiered active decode*
(single sequence, prefix materialized from tiers before every step —
per-step tax). The distinction is central to the results (§11).

## 4. Related work and novelty audit
Full verified review: `research/LITERATURE_REVIEW.md` (27 works) and
`research/RELATED_WORK_MATRIX.md`; audit: `research/RELATED_WORK_AND_NOVELTY_AUDIT.md`.
Nearest neighbours: **KVPR** (ACL Findings 2025; profiler + LP
recompute/transfer split, GPU/PCIe, SSD excluded, profiled once);
**MTDS** (2026; historical load-vs-recompute + adaptive tier eviction,
GPU prefill-level, no quantization tier); **EVICPRESS** (2025; periodic
profiling, joint compress+evict, GPU TTFT objective); **Stream2LLM**
(MLSys 2026; cost-model recompute-vs-swap, offline-profiled, GPU, two
actions); **RDKV** (2026; joint evict+quantize, one-shot). Single-strategy
prior art: PagedAttention, KIVI/KVQuant/QAQ, SnapKV/H2O, CacheGen,
ShadowKV, HiFC, LLM in a Flash (weights), FlexGen/FastServe/Mooncake/
LMCache. **The broad combination is not novel.** The defensible gap tested
here: a continuously re-measured per-block controller during
single-stream decode on a GPU-less CPU jointly spanning retention,
asymmetric quantization, NVMe spill, and valid-prefix recompute, with an
empirical crossover/amortization map (quantization as per-step tax on an
active prefix vs one-shot spill/recompute for dormant state). No
"first system" claim is made.

## 5. Adaptive controller and cost model
Costs (seconds, EMA $\alpha$=0.2, calibrated from measured operations; priors are
conservative non-zero defaults with safe SSD fallback):
`C_restore(ssd)=write+read`, `C_restore(comp)=decompress`,
`C_restore(recompute)=replay_s_per_token × prefix_tokens` (shared across a
sequence's blocks), C_ram (approx. copy). On a budget event the controller ranks
blocks by predicted restore-cost increase per byte freed (greedy
knapsack-lite), respecting min-residency hysteresis and the quality gate
(lossy only if enabled; primary config lossless-only per §1.3 of the
preregistration), demotes until accounted $\le$  budget, logs
{predicted per-action costs, chosen, reason} per decision, and folds
measured times back into the EMAs. A v1 implementation rescanned all
candidates per demotion (O(n²)); measured place overhead diagnosed it
(place_s median 2.44 s vs static-SSD 1.73 s in H v1), and v2 single-pass
ranking fixed it — both versions are reported (§9). Decision *compute*
(ranking) is instrumented separately from data movement for C4.

## 6. Experimental setup
**Testbed (verified each run):** MacBookPro16,1, i7-9750H 6C/12T 16 GiB,
macOS 26.7.3 x86_64, AVX2+F16C+FMA (AVX-512 absent), APFS NVMe; clang 21,
CMake 4.4, Python 3.13/numpy; SmolLM2-135M Q8_0 GGUF
(sha256 5a139571…6bba83b), threads=4, greedy, fixed prompts/seeds,
randomised policy order per repeat block. **Baselines (identical harness):**
RAM-only (budget-exempt reference), static SSD, static zlib, static FP16,
static INT8 (lossy, never pooled with lossless for C1), static recompute,
adaptive. For C1/C3, "best static" = minimum median over budget-compliant
*lossless* statics in the same experiment (pre-registered rule).
**Statistics (§5.2):** $\ge$ 5 repeats primary cells; median+IQR/min–max/n;
bootstrap 95% CI for ratio-of-medians (10,000 paired-block resamples,
seed fixed, method in §10); Wilcoxon signed-rank secondary (n=5 floor:
min two-sided p=0.0625). Budgets are accounted-KV fractions of required
KV (§2), imposed by software accounting. Protocol deviations from the
design are logged where they occur (H reduced scale in v1/v2; H2 at
design scale; C 2048-cell reps=3 and 4096 infeasible at ctx cap; B primary
trace only; Exp I corrected rerun complete — §13).

## 7. Results I — workload shift (Exp H, primary C1)
Protocol §7: two sequences interleaved in quanta with snapshot/restore
switching; metric = makespan excluding one-time prefill; correctness gate
= token-exact vs RAM-only reference. Reduced scale (278/242-token prompts,
gen 32/seq, quantum 8, block 16), 5 repeats (Fig. 2):

| Policy | v2 median (s) | Range | Tight-budget status |
|---|---:|---:|---|
| RAM-only | 1.514 | [1.215, 1.911] | non-compliant (26.5 MB) |
| Static FP16 (lossy) | 1.490 | [1.284, 1.963] | non-compliant (13.3 MB) |
| Static INT8 (lossy) | 1.700 | [1.421, 2.160] | compliant (6.8 MB) |
| **Adaptive** | **3.334** | [2.676, 3.929] | compliant (enforced) |
| Static SSD | 4.149 | [3.720, 6.063] | compliant |
| Static zlib | 6.252 | [5.358, 9.892] | non-compliant (24.6 MB) |
| Static recompute | 37.863 | [34.403, 51.156] | compliant |

All 70 runs token-exact (64/64). **C1 (lossless-compliant class): PASS** —
ratio-of-medians 0.804 $\le$ 0.90 and paired-bootstrap 95% CI [0.646, 0.952]
upper <1.00 (10,000 resamples, seed 20261212; n=5 discreteness caveat:
CI upper is bounded by the max paired ratio 0.952; paired median 0.719,
all 5 paired ratios <1; Wilcoxon two-sided p=0.0625 is the n=5 floor).
**C1 vs compliant INT8: FAIL** (1.961×; CI [1.755, 2.180]) — when lossy
compression is acceptable it dominates. v1 (pre-fix controller) failed
C1 at 1.105×; both versions are retained in raw data. Design-scale H2
(constant-low 35% trace, prompts 1112/968, gen 128, quantum 16, block 64,
5 repeats): adaptive 12.57 s vs SSD 16.63 s (0.756×), INT8 8.76 s,
RAM-only 7.34 s (non-compliant reference); all token-exact. The H2 shift
trace and the corrected G2/I reruns are complete (§9, §13).

## 8. Results II — stable, pressure-step, and length scaling (A/B/C)
**Exp A (stable budget, prompt 512 + gen 128, block 64, 5 reps×3 budgets):**
C2 **FAIL** — at 100% budget adaptive median wall 12.76 s vs RAM-only
10.35 s (1.233× > 1.05×): even with nothing to demote, snapshot +
per-step materialization checks tax the easy case (decision compute
itself is 0.006% median — see C4 — so the tax is harness/data-movement,
not ranking). C3 **PASS** — at 50% budget adaptive 17.38 s vs best
compliant static INT8 19.56 s (0.889×); at 25% adaptive 21.80 s vs SSD
30.32 s (0.719×). Lossless C6: adaptive/SSD/zlib logit max-diff exactly
0.0 and argmax-full in all runs; tiered INT8/FP16 diverge (argmax match
6/128 and 31/128 per run, logit diffs 19.3/26.8 — trajectory divergence
under repeated requantization, §11).
**Exp B (100%→25% at gen 64):** phase totals (median): RAM 11.27 s,
adaptive 13.49 s (phase1 8.87 / phase2 4.61), SSD 26.38 s, INT8 21.85 s,
zlib 58.07 s. Time-to-replan = 0 tokens for adaptive (budget restored at
the first block boundary after the step; accounted series: 0% of samples
above budget+1 block). Logit diffs 0.0 for all lossless policies.
**Exp C (lengths, budgets {100,50}%):** adaptive vs RAM-only medians (per budget; pooled summaries in the raw
JSONs must not be pooled across budgets):
128+64: 1.031x @100%, 0.981x @50%;
512+128: 1.231x @100%, 1.421x @50%;
2048+128: 0.705x @100% (n=3 anomaly - faster than RAM-only, likely an
order/thermal artifact at n=3; not interpreted), 1.592x @50%.
Adaptive beats every compliant static at tight budgets throughout
(SSD/INT8 medians in analysis_c23456.json). The adaptive tax vs RAM
generally grows with context at tight budget (per-step materialization). 4096+128 was infeasible at the 4096 ctx cap
(documented; script supports larger caps on suitable hardware).

## 9. Results III — crossover, compression quality, cost-model validation (G/F/J/E)
**Exp G/G2 (recompute vs retrieval):** replay 10.6-30.0 ms/token (superlinear
in L; G2 rerun exp_g2_20261212_213540 supersedes the first crossover run)
vs warm SSD restore; replay/SSD-warm ratio
54/72/91/110/106/190x at L=64/128/256/512/1024/2048 — **no crossover**.
Codec restore at L=1024 (G2): INT8 0.043 s < FP16 0.080 s < SSD 0.189 s <
zlib 0.376 s $\ll$ replay 19.9 s. Lossless logit diffs exactly 0.0 at every L/method (G2). **Exp F/C7 (perplexity, §4.3 method; Gutenberg #1342,
2048 held-out tokens, hash-logged):** INT8 ΔPPL **+0.171%** (pass leg)
but argmax-vs-RAM **242/256 = 94.5% < 98% → C7 FAIL**; FP16 +0.519% and
246/256 (also fails argmax leg); zlib/SSD ΔPPL exactly 0.000%
(lossless controls). INT8/FP16 are therefore lossy-degraded modes,
never correctness-matched baselines. **Exp J/C8 (held-out MAPE; params
frozen+hashed before held-out cells):** SSD MAPE 18.5% bias −18.5%
(n=5), INT8 26.6% bias +22.7% (n=5), FP16 3.3%, zlib 3.2%, recompute
12.5% bias −0.4% (n=3); cheapest-action agreement 1.00; predicted
crossover = none = measured none. **C8 FAIL** on the int8-MAPE (>20%)
and bias (±10%) sub-criteria — the per-byte model misses per-block-call
overhead at unseen block sizes (48/96 mispredicted 38–65%) — while no op
crosses the design's >30% mechanism-refutation line. **Exp E (SSD
patterns):** warm single-file reads ~3.9 GB/s at 16-token blocks falling
to ~1.9 GB/s at 256-token blocks; direct-ish (F_NOCACHE) and cold-ish
(fresh fsync'd) within ~10–50% depending on layout; file-per-block overhead
visible at small blocks for cold-ish reads. All SSD numbers are labelled
by tier; no true-cold claim is made (macOS has no cache eviction without
sudo `purge`).

## 10. Statistical evaluation
**C1 formal:** point 0.804; paired-block bootstrap (10,000 resamples of the
5 repeat indices jointly, seed 20261212, percentile CI) [0.646, 0.952];
unpaired sensitivity [0.550, 0.952]; median paired ratio 0.719 (all five
paired ratios <1: 0.646/0.952/0.693/0.776/0.719); Wilcoxon exact
two-sided p=0.0625 (the n=5 floor — significance at 0.05 is unattainable
with five pairs two-sided, attainable one-sided at 0.031). We claim the
pre-registered median+CI criterion as met and report the discreteness
caveat alongside; we do not convert this into a significance claim beyond
the design.
**C2 FAIL** (1.233× > 1.05×, §8). **C3 PASS** (0.889× @50%, 0.719× @25%).
**C4 PARTIAL:** ranking/compute overhead median 0.0057% of e2e (max
0.021%) — pass on the compute leg; per-decision p95 was not recorded
(sum/count/max only), and end-to-end place time in H (34.7% of adaptive
makespan, mostly per-block-file SSD fsync writes) is data movement, not
decision compute — C4 as literally written (controller wall $\le$ 2%) is
therefore **not** claimed satisfied.
**C5 PASS:** adaptive accounted peaks equal budgets exactly in A
(7.37/14.75/29.49 MB at 25/50/100%); B series 0.0% of samples above
budget+1 block across reps; zero token-id loss in all runs.
**C6 PASS (lossless):** argmax 100% everywhere; logit max-diff exactly
0.0 in A (adaptive/SSD/zlib vs RAM) and B, and in G restore probes.
**C7 FAIL** (§9). **C8 FAIL** (§9). **C9 NOT TESTED** (ex-post oracle not
constructed). **C10 PASS** (corrected Exp I rerun, §10).

## 11. Ablation, sensitivity, and negative results
Block size (workload-shift ablation, gen16): larger blocks faster for adaptive and SSD (adaptive 1.684->0.882 s from 8->64 tokens; SSD 2.523->1.294 s) but non-monotonic for INT8 (0.872/0.951/1.109/0.799 s); budget sweep adaptive 1.479 s @15% -> 0.840 s @100% (monotonic). H v1→v2 is itself
an ablation: O(n²) ranking cost 0.25 makespan points (§7). Negative
results preserved: (i) recompute never wins for full-prefix restore on
this hardware (54-190x, §9) — its niche is dormant/resume-only and even
there SSD dominates warm; (ii) zlib on FP32 KV is near-useless (~0.93x by baseline_check rerun, no stored artifact; slowest restore in stored G data) — lossless tier of choice is SSD; (iii) INT8/FP16
dominate makespan whenever acceptable (H: 1.70/1.49 s) yet fail C7 — the
speed/quality frontier is real and adaptivity does not dissolve it;
(iv) in tiered active decode, repeated requantization destroys greedy
trajectory agreement (INT8 6/128 tokens) even though single-round-trip
perplexity is nearly unchanged (+0.171%) — teacher-forced quality and
free-running agreement must not be conflated; (v) adaptive loses to
RAM-only whenever budget is ample (§8, C2) — the per-step materialization
tax vs RAM grows with context at tight budget (C per-budget: 0.98x @128/50% to 1.59x @2048/50%; @100% 2048 cell is an n=3 anomaly, §8).

## 12. Threats to validity
Single machine (2017 i7 laptop, thermal throttling possible; randomised
order + medians mitigate, absolute times are ±20% class); macOS-only
(no perf counters — wall time + rusage only; APFS page cache makes warm
SSD reads partially memory reads — tier-labelled per §4.2 of the design;
memory compressor makes RSS unusable as budget, hence accounted bytes);
single engine (Torchless) and single primary model (SmolLM2-135M; 1.7B
subset not run — runtime-blocked); Python harness overhead inside e2e
timings (split-reported per switch); per-block-file SSD layout with
per-file fsync penalizes every SSD policy equally (single-file layout
compared only at syscall level in Exp E); n=5 primary cells (bootstrap
discreteness, §10); greedy repetitive workloads weaken lossy-agreement
evidence outside the teacher-forced PPL test.

## 13. Limitations and blocked items
Exp I first run crashed (harness restore bug, diagnosed and fixed) and its
first rerun truncated final quanta (harness bug, fixed); the corrected
rerun is complete and provides the C10 evidence (matrix). Exp G2 first run
crashed at CSV save (script fixed; rerun completed - §9 numbers).
Exp D as a standalone protocol (block×budget×recompute-only policies)
was covered partially by ablations, not run standalone. Static-recompute
arms at gen128 in A/B are O(n²)-infeasible (per-step replay $\approx$ 40+ min/run
estimated; reduced gen16 cell + full script retained). Linux/io_uring and
llama.cpp backends are future work (portability boundary documented);
1.7B confirmatory subset runtime-blocked on this hardware.

## 14. Conclusion and publication-readiness verdict
MOSAIC demonstrates a working, budget-enforcing, measurement-calibrated
per-block controller whose measured value is regime-specific: **+20%
vs the best lossless budget-compliant static under workload shift
(C1 PASS formal, n=5 bounds), −49% vs lossy INT8 whenever INT8 quality
is acceptable (C1-class FAIL by design separation), never via recompute
on this hardware (54-190x penalty, no crossover), at the cost of a
stable-ample tax that fails C2 (1.23×) and a cost model that fails C8
held-out bias/MAPE sub-criteria while still choosing the cheapest action
every time.** The durable contribution is the measured map itself:
retention wins ample, INT8 wins speed-if-lossy, SSD wins lossless-tight,
zlib loses, recompute loses everywhere measured, and adaptivity's edge
is confined to the lossless-tight/dormant regime. **Verdict: RESEARCH
COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.** Blocking items:
C2/C7/C8 failures (honest results, but they bound the claims), C9
untested, n=5 statistical limits, single
machine/model. A submission could defensibly claim the §9–§11 map as a
negative/boundary-results paper; it cannot claim a generally superior
adaptive policy.

## 15. References (verified; full review in research/LITERATURE_REVIEW.md)
KVPR, ACL Findings 2025 · MTDS, Complex & Intelligent Systems 2026 ·
EVICPRESS, arXiv Dec 2025 · Stream2LLM, MLSys 2026 · RDKV, arXiv May 2026 ·
LLM in a Flash, ACL 2024 · CacheGen, SIGCOMM 2024 · ShadowKV, ICML 2025 ·
HiFC, NeurIPS 2025 · PagedAttention/vLLM, SOSP 2023 · KIVI, ICML 2024 ·
KVQuant, NeurIPS 2024 · SnapKV, NeurIPS 2024 · H2O, NeurIPS 2023 ·
FlexGen, arXiv 2023 · FastServe, arXiv 2023 · Mooncake, arXiv 2024 ·
LMCache, arXiv 2025 · TurboQuant, arXiv 2025 · llama.cpp/ggml (repo).
Items flagged UNVERIFIED in the review (venues of TurboQuant/EVICPRESS/
Mooncake awards, exact HiFC hardware) are not relied upon for any claim.

## 16. Reproducibility appendix
Build: `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j`
(+ copy `build/libq8.dylib`, `build/libmosaic.dylib` per docs/BUILD.md).
Tests: `./build/mosaic_tests` (68 checks); ASan/UBSan via
`-DMOSAIC_SANITIZERS=ON` (docs/TESTING.md). Experiments (from repo root,
sequential only): `python3 benchmarks/baseline_check.py`,
`exp_workload_shift.py`, `bootstrap_c1.py`, `exp_f_ppl.py` (Gutenberg #1342
download, sha256 logged), `exp_j_mape.py`, `exp_e_ssd.py`, `exp_g2.py`,
`exp_abc.py --exp A|B|C`, `exp_i_conc.py`, `exp_h2.py`, `analysis_c23456.py`.
Figures: `python3 research/figures/scripts/make_figures.py`
(manifests in `research/figures/manifests/` carry per-figure source hashes).
Raw evidence: `benchmarks/results/` (never modified; new runs write new
timestamped files). Hardware/env: `docs/HARDWARE.md`.
Audit trail: `FINAL_RESEARCH_AUDIT.md`, `research/FINAL_PROJECT_STATE.md`,
`research/EXPERIMENT_COMPLETION_MATRIX.md`, `research/STATISTICAL_VALIDATION.md`,
`research/ENGINEERING_VALIDATION.md`, `research/INDEPENDENT_REPRODUCTION_AUDIT.md`.

---

# V1.1 Addendum (post-freeze experiments, branch research/v1.1-improvements)

This addendum reports only post-v1.0 experiments. V1.0 results above are
unchanged; new runs use new timestamped artifacts on the v1.1 branch.

## A. C9 oracle (analysis of existing H v2 data)
Per-phase best-static oracle (labelled ESTIMATE from aggregate switch sums;
per-switch records were not stored): lossless oracle median 2.996 s ->
adaptive/oracle **1.113x PASS** (<=1.15). Any-policy oracle (incl.
RAM/INT8) median 1.548 s -> 2.154x FAIL. Both reported
(`benchmarks/results/analysis_c9_c8v2.json`).

## B. Exp D standalone subset (block sizes x budgets, tiered decode)
Blocks {16,64,256} x budgets {50,25}% x {adaptive, SSD}, prompt 1024 + gen 128,
reps 5, all token-exact 128/128 (`exp_d_20261213_100940`):
adaptive beats SSD at every cell (e.g. bs16@25%: 120.7 vs 205.7 s;
bs256@50%: 21.2 vs 34.9 s). Larger blocks are much faster for both policies
(per-block file/call overhead dominates at bs16). Recompute arm not run
(O(n^2) per-step replay infeasible at len 1152; script retained).

## C. Exp B secondary traces
25%->100% @gen64: adaptive 20.0 s, SSD 27.5 s, INT8 16.5 s, zlib 58.2 s
(replan 0 tokens). 50%->15%: adaptive 16.22 s (vs INT8 16.83 s - adaptive
faster and lossless), SSD 27.3 s, zlib 56.3 s. Logit diffs 0.0 lossless.

## D. Selective quantization (C7 investigation — still FAIL)
Teacher-forced span (same protocol): int8_Konly dPPL +0.591%, argmax-vs-RAM
249/256 (97.3%, needs >=251); int8_Vonly -0.283%, 245/256; int8_halfblocks
+1.033%, 245/256. **No selective scheme passes C7.** Memory saved at best
37% (half payload) vs 74% full. Quality-aware gating does not rescue
transparency on this span for these schemes (`exp_f_selective_20261213_101411`).

## E. C8 model v2 (per-block term) — no improvement
Refit on re-measured calibration (int8/fp16/zlib rows were not stored in
Exp J; re-measured this branch), evaluated on the SAME held-out cells:
int8 MAPE 29.5% (v1 26.6%), fp16 3.5% (v1 3.3%), zlib 9.6% (v1 3.2%).
The per-block term overfits collinear calibration data and worsens
held-out error. **C8 remains FAIL; v2 form rejected** (`exp_j_v2_20261213_104438`).

## F. 1.7B feasibility probe (not a preregistered cell)
SmolLM2-1.7B Q8_0, prompt 512 + gen 32, block 64, ample budget, single run:
RAM-only 80.5 s, adaptive 74.9 s, first-8 generated tokens identical.
A preregistered-style 1.7B subset is feasible at roughly 7 tokens/s
end-to-end in this probe (544 tokens in ~75-80 s including token-by-token
prefill); full subset not run in v1.1 (`exp_17b_probe_20261213_103935`).

## G. Updated criteria
C9 PASS (lossless oracle, labelled estimate) · C10 PASS (corrected rerun,
0.753x N=2 tight) · C7 remains FAIL (selective schemes also fail) ·
C8 remains FAIL (v2 form rejected). All other verdicts unchanged.

## H. C2/C4 v1.1 follow-ups
C4 p95 now instrumented (0.44 ms/call, 10.4 us/decision amortized, 0.061%
of wall — both legs pass). C2: profiling traced the ample-budget tax to
per-step get_meta queries in tiered decode (0.82 s of 0.89 s overhead);
a local demoted-set cache removes them when nothing is demoted.
Re-measured ample ratio (same protocol, reps 5 randomized, rounds artifact c2fix_ample_20261213_123634.json): 0.999x (medians 9.189 vs 9.196 s, first-rep tokens identical); overhead profile probe_c2_profile_20261213_123451.json (meta 0.82s -> 0.00s).
The v1.0 C2 FAIL stands for the v1.0 driver; the v1.1 driver passes C2.

## I. C7/C8 v2 attempts (both negative)
Selective hybrids (error-ranked): Konly80 argmax 249/256, err20 248/256 —
still below the 251 threshold. C8 model v3 (per-block term fit on
multi-block-size calibration): held-out MAPE int8 27.0% / fp16 10.7% /
zlib 7.1%, all worse than v1. Both lines of attack are closed as
negative results; C7/C8 remain FAIL.
