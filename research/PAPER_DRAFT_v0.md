# MOSAIC: Memory-Orchestrated System for Adaptive Inference on CPUs

**Status: DRAFT with measured results filled from `benchmarks/results/`
(workload_shift v1/v2, crossover, ablations). Numbers below are medians
over the stated repeats; raw files are the ground truth.**

## Abstract (draft)
We present MOSAIC, a CPU-native KV-cache memory orchestrator for LLM
inference on commodity laptops without GPUs. MOSAIC manages KV state in
blocks across four tiers — RAM, compressed RAM, NVMe SSD, and
dropped-with-valid-prefix-recompute — and selects placements online with an
EMA-calibrated cost model under a hard accounted RAM budget. On a 2017
Intel i7 (SmolLM2-135M, workload-shift protocol, 5 repeats), the adaptive
controller's median makespan is 3.33 s vs 4.15 s for the best lossless
budget-compliant static policy (SSD) — a 20% improvement — but 1.96× slower
than a static INT8 tier (1.70 s) whenever lossy compression is acceptable.
Prefix recomputation is 73–101× slower than SSD restore at every measured
prefix length (64–1024 tokens): no crossover exists on this hardware/stack.
We report these regimes honestly, including a diagnosed-and-fixed
controller-overhead failure (v1) and the conditions under which adaptivity
should not switch. Prior-art positioning is in LITERATURE_REVIEW.md: the
constituent techniques are established (KVPR, MTDS, EVICPRESS, Stream2LLM,
RDKV, …); our contribution is the continuously re-measured per-block
controller during single-stream CPU decode and its measured
crossover/amortization structure.

## 1. Introduction
Single-stream CPU decode is memory-bound; KV grows with context and
competes with weights+OS in 16 GiB. Fixed policies (always RAM / always
spill / always quantize / always recompute) each lose in some regime.
Hypothesis H: online measured-cost placement beats best fixed policy under
workload shift, subject to budget + quality constraints. Falsification
criteria pre-registered (EXPERIMENT_DESIGN C1–C10).

## 2. Background & related work
Full review: `research/LITERATURE_REVIEW.md` (27 works, verified 2026-12-12)
and `research/RELATED_WORK_MATRIX.md`. The broad combination "adaptively
choose among retain / compress / offload / recompute from measured cost"
is established prior art; MOSAIC claims no novelty for its constituents:
- **KVPR** (ACL Findings 2025): profiler + LP recompute/transfer split.
  Profiled once, GPU/PCIe transfer, SSD explicitly excluded.
- **MTDS** (Complex & Intelligent Systems, 2026): historical load-vs-recompute
  choice + adaptive tier eviction. GPU prefill-level, no KV quantization tier.
- **EVICPRESS** (arXiv Dec 2025): periodic profiling, joint compress+evict
  placement. GPU multi-context TTFT objective.
- **Stream2LLM** (MLSys 2026): cost-model recompute-vs-swap preemption.
  Offline-profiled, GPU, two actions.
- **RDKV** (arXiv May 2026): joint evict+quantize allocation, one-shot.
Single-strategy prior art includes PagedAttention (vLLM), KIVI/KVQuant/QAQ
(KV quantization), SnapKV/H2O (eviction), CacheGen, ShadowKV, HiFC,
LLM in a Flash (weight offload), FlexGen/FastServe/Mooncake/LMCache (tiering).
Our narrower gap (§16 of the review): a continuously re-measured per-block
controller during single-stream decode on a GPU-less CPU with a hard RAM
budget shared with weights/OS, jointly spanning FP32 retention, asymmetric
KV quantization, local NVMe spill, and valid-prefix recompute — plus the
measured cost-crossover structure on vintage CPU hardware, where
quantization is a per-step tax and spill/recompute are one-shot costs.

## 3. System
3.1 Backend: vendored Torchless AVX2 engine (SmolLM2-135M Q8_0), flat FP32
KV window, additive accessor patch. 3.2 Block manager & tiers (RAM,
compressed RAM w/ Raw/Zlib/FP16/INT8, SSD POSIX+crc32+fsync option,
dropped-valid-prefix). 3.3 Cost model (seconds; EMA per-byte rates; safe
fallbacks). 3.4 Controller (greedy min restore-cost/byte under budget,
min-residency hysteresis, lossy gating, decision log). 3.5 Switching
semantics (snapshot/place/restore; active prefix always materialized).

## 4. Cost structure microbenchmarks (Exp G)
`crossover_20261212_171211.csv` (iters=3): replay 9.1–16.9 ms/token
(growing with L); SSD restore 0.27–0.39 GB/s warm; replay/SSD ratio
73–101× at L=64…1024. **No crossover.** Codec restore at L=1024:
INT8 0.032s < FP16 0.054s < SSD 0.172s < Zlib 0.246s ≪ replay 17.27s.
Zlib ≈0.93× on FP32 KV (near-useless lossless tier); INT8 ≈0.25×, FP16 0.5×.

## 5. Workload-shift evaluation (Exp H, primary)
Protocol §7 of EXPERIMENT_DESIGN (2 seqs, 278/242-token prompts, quantum 8,
budget ample→30%→ample, 5 repeats, threads=4 greedy; all cells token-exact
64/64). Median makespan excl. prefill (v2, single-pass controller):
ram_only 1.514* · fp16 1.490* · int8 1.700† · **adaptive 3.334** ·
ssd 4.149 · zlib 6.252* · recompute 37.863 (*non-compliant at tight budget;
†compliant but lossy). C1 vs best lossless-compliant (SSD): 0.80 PASS (v2);
v1 was 1.10 FAIL (O(n²) controller rescan, diagnosed+fixed — both versions
reported in BENCHMARK_RESULTS.md). Preregistered bootstrap (§5.2, remediation
`bootstrap_c1.json`): paired-block 95% CI for ratio-of-medians =
[0.646, 0.952] (10,000 resamples, seed 20261212), upper <1.00 → formal C1
legs pass, with n=5 discreteness caveat (Wilcoxon exact p=0.0625, the n=5 floor).
C1 vs compliant INT8: 1.96 FAIL.
C5 budget: adaptive enforces accounted ≤ budget (code+tests; tight-phase
accounted series now sampled in remediation A/B/H2 runs).
C4: ranking/compute time is instrumented separately in remediation runs;
historically place_s (~35% of adaptive makespan in v2) bundles per-block-file
SSD writes with fsync — the ≤2% criterion is evaluated on decision compute
in remediation results, with data-movement reported separately.

## 6. Ablations
`ablations_20261212_171733.csv` (2 repeats, gen16, all token-exact):
block size 8→64 improves adaptive 1.684→0.882s (beats static_ssd at every
size); tight budget 15%→100% improves adaptive 1.479→0.840s monotonically.
Lossy sub-study (C7, remediation `exp_f_ppl_20261212_175541.json`, §4.3
method on Gutenberg #1342, 2048-token held-out text): INT8 ΔPPL **+0.171%**
(pass leg ≤+2%) but argmax-vs-RAM **242/256 = 94.5% < 98% → C7 FAIL**
(transparency refuted). FP16 Δ+0.519%, argmax-vs-RAM 246/256 (also fails).
Zlib/SSD controls Δ=0.000% (lossless exactness verified in-engine).
INT8/FP16 remain classified lossy-degraded; workload argmax agreement
(64/64) does not generalize to teacher-forced span agreement.

## 7. Discussion: when adaptivity should not switch
*Hypothesis (tested in remediation Exps A/B tiered decode, see §5 addendum):*
for an *active* sequence, any non-resident prefix block must be
re-materialized before every decode step, so quantization/spill impose a
per-step tax proportional to prefix size, whereas for a *dormant*
(switched-out) sequence they are one-shot restore costs at switch-in.
Hysteresis / min-residency exists to avoid oscillatory demotion of
soon-reused blocks. macOS confounds: memory compressor (RSS unreliable —
budgets are accounted bytes), APFS page cache (warm-tier SSD numbers;
direct-ish = F_NOCACHE), no perf counters (wall time + rusage only).

## 8. Limitations & future work
- Single-process switching model (not OS preemption); Exp I is time-sliced
  simulated concurrency in one process (§2-I note), not parallel decode.
- SSD tier = one file per block with per-file fsync (place cost fsync-bound);
  preregistered single-snapshot-file layout compared only at syscall level
  in Exp E. A single-file tier is future work.
- C4 (controller ≤2% e2e): ranking compute instrumented separately in
  remediation runs; placement data-movement (incl. fsync) historically
  bundled into place_s and dominates adaptive makespan share — stated,
  not hidden.
- One machine, primary model SmolLM2-135M; 1.7B confirmatory subset
  (design §7.2/§8 Phase 5) NOT run — blocked by runtime budget on this
  hardware (scripts retained for suitable hardware).
- Exp A/B static-recompute arms at gen128 infeasible here (per-step prefix
  replay is O(n^2)); reduced cells only, full protocol retained.
- Linux (io_uring, perf counters) and llama.cpp portability backends future.
- INT8 is lossy (C7 refuted as transparent, §6); FP16 likewise fails the
  ≥98% argmax leg on the PPL span. Lossy tiers must never be pooled with
  lossless comparisons.

## 9. Conclusion
Hypothesis supported ONLY in the lossless budget-compliant regime
(adaptive beats static SSD by 20%); refuted vs lossy INT8 static and vs
non-compliant RAM/FP16 baselines. The durable contributions are the
measured cost structure (no recompute crossover; per-step quantization tax
vs one-shot spill costs; zlib useless on FP32 KV) and a validated
budget-enforcing controller whose overhead failure mode was found, fixed,
and reported. MOSAIC is not claimed state-of-the-art.

## Reproducibility
Build/test/bench commands in docs/; raw results in benchmarks/results/;
model SHA-256 in workload_shift JSON.
