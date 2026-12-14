# MOSAIC V3: Adaptive KV-Cache Memory Orchestration with Verified Runtime Reclamation on CPU Inference Runtimes
## Research paper candidate (not submitted; frozen v1.0/v1.1/V2 drafts untouched)

### Abstract
We present MOSAIC V3, a CPU-native KV-cache memory-orchestration system
operating on two real inference backends (vendored Torchless; patched
llama.cpp). The system manages per-block RAM/compressed/SSD/recompute tiers
under a hard accounted budget with an EMA-calibrated cost-model controller.
V3 adds *verified runtime reclamation*: an mmap-backed KV buffer type in
llama.cpp whose pages are actually `munmap`ed after demotion and remapped
on restore. On macOS (135M, 4096-token prompt, 188.7 MB KV) adaptive
reclamation reduces process resident memory by 117.0 MB per cycle (122.7 MB
unmapped; ratio 0.999–1.000) with byte-exact restoration and token-identical
continuation over repeated cycles; static reclamation shows −62.5 MB
(65.6 MB unmapped); a no-reclaim control is flat. The same experiment on a
Linux GitHub runner (tiny GGUF, 50 MB KV) shows −17.0/−32.0 MB (unmapped
17.5/32.7 MB, accounting ratio ≈1.000) with 6/6 fault tests passing on both
platforms. A two-sequence interleaved workload proves per-sequence
isolation: reclaiming one sequence's blocks (23.6 MB) does not disturb the
other's live generation. Policy replay on a recorded trace shows
activity-aware demotion matching an oracle bound (122 wasted demotions vs
148 static / 172 LRU), with the deployable controller validated separately
in live runs. Historical preregistered failures are preserved: INT8
transparency (C7 FAIL) and held-out cost prediction (C8 FAIL; a bias-
correction hypothesis was tested exploratory and rejected). All evidence
is raw, checksummed, and reproducible from a private repository.

### 1. Motivation & related work
CPU-only LLM inference makes KV memory first-order. Prior art (KVPR, MTDS,
EVICPRESS, Stream2LLM, RDKV, and 22 further verified works in
research/LITERATURE_REVIEW.md) combines retention/compression/offload/
recompute largely on GPUs. MOSAIC's claim is narrower and falsifiable:
measured-cost online control on CPU runtimes, with *operating-system-level*
proof that demoted memory actually leaves the process.

### 2. System architecture
C++17 `libmosaic` (BlockManager tiers, codecs Raw/Zlib/FP16/INT8, EMA
CostModel, AdaptiveController v2) behind a C ABI; Python drivers for two
backends. llama.cpp integration is a 459-line isolated patch adding
`llama_kv_copy_out/in` and `llama_kv_reclaim` over a custom mmap ggml
buffer type; unsupported configurations (non-unified caches, transposed
storage, non-F32) return explicit failure — never silent fallback.

### 3. Runtime reclamation (core mechanism)
Stock llama.cpp allocates one ggml buffer for all KV; blocks are slices,
not allocations. `MADV_FREE` was measured ineffective on idle macOS
(205 MB → 205 MB resident). The mmap buffer type makes pages owned and
individually `munmap`-able: reclaim page-rounds block spans inward,
unmaps, records holes; `copy_in` remaps holes `MAP_FIXED` before writing.
Measured on macOS and Linux (§5): resident drops track unmapped bytes at
ratio 0.999–1.000.

### 4. Multi-request support
Per-sequence block ownership via `seq_pos_get` + stream-aware tensor
selection; interleaved two-sequence execution with mid-flight reclaim of
one sequence while the other generates: both token-exact vs solo baselines.

### 5. Experimental methodology & results
Preregistered C1–C10 (v1.0, thresholds unchanged); V3 adds: reclamation
4-arm experiment (A unmanaged / B demote-no-reclaim / C static+reclaim /
D adaptive+reclaim; macOS 135M 4096-tok, RSS via mach TASK_VM_INFO;
Linux tiny-GGUF via CI, VmRSS + page faults), 6 fault tests/platform,
2-sequence isolation, policy replay (5 policies, oracle bound labelled
non-deployable), n=10 reps. Headline numbers in Abstract; full tables in
research/MOSAIC_V2_RUNTIME_RECLAMATION_REPORT.md and V3 artifacts.
Managed overhead (n=10): snapshot 0.034 s + demote 0.241 s + restore
0.057 s medians on 256-token demo; tokens exact 10/10.

### 6. Failure analysis
C7: INT8 argmax agreement 94.5% < 98%; all selective hybrids ≤249/256.
C8: int8 held-out MAPE 26.6% > 20% across three model forms; exploratory
bias correction rejected (L-dependent bias; cross-half MAPE worsens
3.4%→35.2%). Snapshot allocator retention (~180 MB transient in-process)
disclosed. Linux full-model benchmarks blocked (no download path);
ARM blocked (no hardware).

### 7. Limitations & reproducibility
research/MOSAIC_V3_LIMITATIONS.md; artifact evaluation:
research/MOSAIC_V2_REPRODUCTION_GUIDE.md (+ V3 CI workflow
linux-reclaim.yml, dispatch/path-triggered).

### 8. Conclusion
MOSAIC V3 demonstrates end-to-end, OS-verified KV memory reclamation on
two CPU runtimes and two operating systems, with honest negative results
bounding where adaptive control does not yet pay. Publication readiness
is not claimed.
