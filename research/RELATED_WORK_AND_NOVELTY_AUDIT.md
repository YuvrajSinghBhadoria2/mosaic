# MOSAIC — Related Work and Novelty Audit

Basis: `research/LITERATURE_REVIEW.md` (27 works; titles/authors/venues
verified 2026-12-12 against arXiv/publisher pages, UNVERIFIED items flagged
inline there and not relied on here) + `research/RELATED_WORK_MATRIX.md`.
No new references are introduced by this audit.

## Nearest neighbours (verified subset) and exact deltas
| Work | What it does | Why MOSAIC is different (narrow) | Overlap risk |
|---|---|---|---|
| KVPR (ACL Findings 2025) | profiler + LP split recompute vs transfer | profiled once; GPU/PCIe; SSD excluded by authors | cost-model split idea is prior art |
| MTDS (Complex & Intelligent Systems 2026) | historical load-vs-recompute + adaptive tier eviction | GPU prefill-level granularity; no quantization tier | historical-latency choice is prior art |
| EVICPRESS (arXiv Dec 2025) | periodic profiling, joint compress+evict placement | GPU multi-context TTFT objective | periodic profiling is prior art |
| Stream2LLM (MLSys 2026) | cost-model recompute-vs-swap preemption | offline-profiled; GPU; two actions only | two-action cost model is prior art |
| RDKV (arXiv May 2026) | joint evict+quantize bit allocation | one-shot after prefill | joint evict+quantize is prior art |
| HiFC (NeurIPS 2025) | hierarchical KV cache (host/SSD tiers) | GPU-centric serving | tiered KV storage is prior art |
| ShadowKV (ICML 2025) | CPU-offloaded KV with sparse attention | sparse-attention algorithm, not placement policy | CPU offload is prior art |
| CacheGen (SIGCOMM 2024) | compressed KV transfer(streaming) | network transfer encoding, not local placement | KV compression is prior art |
| LLM in a Flash (ACL 2024) | flash-resident FFN weights + predictor | weights, not KV; trained predictor | flash offload is prior art |
| KIVI/KVQuant/QAQ; SnapKV/H2O | KV quantization; eviction heuristics | codecs/policies as components | per-codec claims barred |
| PagedAttention (SOSP 2023) | paged KV allocation | allocation substrate, not tier policy | block paging is prior art |

## Claims MOSAIC must NOT make
- Not first adaptive / cost-aware / multi-tier KV manager (all five neighbours precede it).
- Not first to combine compression+offload+recompute (EVICPRESS/MTDS/KVPR cover combinations).
- Not first CPU KV offload or KV quantization (ShadowKV/KIVI lineage).
- No SOTA throughput claim (single laptop, single model primary, n=5 primaries).

## Defensible contribution (as far as evidence supports)
1. **Empirical boundary map on GPU-less CPU hardware:** measured crossover
   absence (replay 73–101× SSD restore, L≤1024 + 2048 cells), per-step vs
   one-shot cost asymmetry (tiered A/B/C vs switching H), zlib-on-FP32-KV
   near-uselessness (~0.93×), and repeat-requantization trajectory collapse
   (INT8 6/128 in tiered decode vs +0.171% teacher-forced ΔPPL) — a coherent
   negative/boundary-results package the GPU-centric neighbours do not provide.
2. **A working continuously-recalibrated per-block controller** with formal
   C1 evidence in the lossless-tight regime (0.804×, CI [0.646, 0.952], n=5)
   and honest failures elsewhere (C2/C7/C8) — positioned as measurement,
   not as a generally superior policy.

## Novelty verdict
**Novelty: PARTIAL/NARROW, empirical rather than conceptual.** The defensible
claim is the CPU-only measured boundary map + validated controller in the
lossless-tight regime. Any broader novelty claim would be contradicted by
KVPR/MTDS/EVICPRESS/Stream2LLM/RDKV. The paper (§4/§14) is written to this
line; the independent reproduction audit re-checks it.
