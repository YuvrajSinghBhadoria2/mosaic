# MOSAIC — Novelty Hypothesis (honest assessment)

Based on `LITERATURE_REVIEW.md` / `RELATED_WORK_MATRIX.md` (27 works verified
2026-12-12; see those files for per-paper evidence and UNVERIFIED flags).

## What is NOT novel
The broad combination "adaptively choose among retain / compress / offload /
recompute using measured costs" is already implemented in parts by verified
2025–26 prior art:
- **KVPR** (ACL Findings 2025): profiler + LP split of recompute vs transfer.
  Differences: profiled once, GPU/PCIe transfer, SSD excluded by authors.
- **MTDS** (Complex & Intelligent Systems, Jan 2026): historical load-vs-
  recompute choice + adaptive tier eviction. Differences: GPU prefill-level
  granularity, no KV quantization tier.
- **EVICPRESS** (arXiv Dec 2025): periodic profiling, joint compress+evict
  placement. Differences: GPU multi-context TTFT objective.
- **Stream2LLM** (MLSys 2026): cost-model recompute-vs-swap preemption.
  Differences: offline-profiled, GPU, two actions only.
- **RDKV** (arXiv May 2026): joint evict+quantize bit allocation.
  Differences: one-shot after prefill, not continuously re-decided.
- Plus single-strategy prior art: PagedAttention, KIVI/KVQuant/QAQ
  quantization, SnapKV/H2O eviction, CacheGen, ShadowKV, HiFC, LLM in a Flash
  (weights), FlexGen/FastServe/Mooncake/LMCache tiering.

MOSAIC must therefore NOT claim novelty for: adaptive tier choice per se,
cost models per se, KV quantization, SSD offload, or prefix recomputation.

## Defensible narrower gap (the MOSAIC contribution to test)
A **continuously re-measured, per-block controller during single-stream decode
on a GPU-less CPU** (2017 Intel i7, 16 GB RAM shared with weights/OS, AVX2
macOS), jointly choosing among retain-FP32 / retain-quantized (FP16, INT8) /
NVMe spill / drop-and-recompute-valid-prefix from LIVE measured costs, with:
1. A measured cost-crossover/amortization study on vintage CPU-only hardware:
   quantization is a per-step tax on the active prefix; spill/recompute are
   one-shot restore costs at switch-in. The crossover structure differs from
   GPU/PCIe settings and is currently unmeasured in prior art.
2. A working online controller benchmarked against best static policies AND
   faithful re-implementations in spirit of MTDS/EVICPRESS/Stream2LLM-style
   decision rules (history-based choice, periodic profiling, two-action swap).
3. Conditional negative results: identifying regimes where adaptivity should
   NOT switch (hysteresis prevents oscillation losses) — publishable either way.

## Falsifiable claims (pre-registered in EXPERIMENT_DESIGN.md)
- C1 (primary): in workload-shift Exp H, adaptive makespan ≥10% better than
  best budget-compliant static (ratio ≤0.90, bootstrap CI upper <1.00), else
  the central hypothesis is REFUTED for this hardware regime.
- C2/C3: no regression vs RAM-only (ample budget) / best static (tight).
- C4: controller overhead ≤2% of e2e.
- C5: accounted KV never exceeds budget (+2 blocks slack); no token loss.
- C6: lossless paths token-exact vs RAM-only (argmax + logit ≤1e-3).
- C7: INT8 transparency gated separately (argmax ≥98%, ΔPPL ≤+2%) else lossy-only.
- C8: held-out cost prediction MAPE ≤30%; cheapest-action agreement ≥70%;
  crossover prediction within 2×.
- C9/C10: ablations — controller-off / LRU / one-action-disabled identify the
  active ingredient; block-size sensitivity reported.

## Identity guardrails
Project identity unchanged (mission §1). If C1 fails, MOSAIC reports the
negative result, the measured crossover structure, and the conditions under
which static policies dominate — that is a valid research outcome and will be
stated as such, not rebranded.
