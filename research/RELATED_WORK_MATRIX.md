# MOSAIC Related-Work Matrix

Companion to `LITERATURE_REVIEW.md` (same directory). Every row's bibliography was
checked 12 Dec 2026 against arXiv/publisher/repo pages; see the review for
per-paper Title/Authors/Date/Venue/Problem/Architecture/Hardware/Strategy/
Setup/Limitations/Overlap, and for UNVERIFIED flags. Numbers quoted in the review
are each paper's own reported results — nothing here was measured for MOSAIC.

**Column key**

- *Strategy:* **retain** = keep KV resident (possibly paged); **compress** =
  quantization/low-rank/entropy coding while resident; **offload** = spill to a
  slower tier (host RAM / SSD / remote) and reload; **recompute** = drop KV and
  rebuild it (from tokens, activations, or hidden states); **evict** = discard KV
  irreversibly; **hybrid** = system combines ≥2 of these under one policy.
- *Online decision?* = placement/action re-decided at runtime (not only at config
  or admission time).
- *Measured-cost based?* = decision uses costs measured/profiled on the target
  system (vs assumed constants or quality-only heuristics). "Offline-profiled"
  counts as partial — see Notes.
- *CPU-native?* = designed to run well with no GPU (not merely "has a CPU fallback").

| Paper | Year/Venue | Strategy (retain/compress/offload/recompute/evict hybrid) | Hardware | Online decision? | Measured-cost based? | CPU-native? | Key limitation vs MOSAIC |
|---|---|---|---|---|---|---|---|
| LLM in a Flash (Alizadeh et al.) | 2024 / ACL (arXiv Dec 2023) | Offload (weights, not KV) + compress-by-sparsity | Apple M1 Max/M2 Ultra CPU+Metal; RTX 4090 | Partly (windowing/predictor per token; policy fixed offline) | Partly (flash cost model; predictor trained offline) | Partly (CPU backend shown; Apple-Silicon flash) | Targets FFN weights with trained ReLU predictor; single-batch; no KV tiering/recompute choice |
| KVPR (Jiang et al.) | 2025 / ACL Findings (arXiv Nov 2024) | Hybrid: partial recompute + offload (CPU RAM→GPU), overlapped | A100 40 GB, PCIe 4.0 x16, EPYC CPU | No (split profiled once at start; authors defer dynamic profiling) | Yes (profiler: PCIe BW + GPU speed; LP split) | No (GPU/PCIe problem) | SSD explicitly out of scope; no quantize/evict; assumes overlap hides cost (false single-stream CPU) |
| CacheGen (Liu et al.) | 2024 / SIGCOMM (arXiv Oct 2023) | Compress (encode for streaming) + retain-on-reload | GPU serving, network fetch of shared context KV | Yes (per-segment compression vs bandwidth) | Partly (bandwidth-adaptive; objective is network delay) | No | Optimizes transmission of reused context, not local residency under RAM pressure; no spill/recompute/evict choice for a growing local cache |
| ShadowKV (Sun et al.) | 2025 / ICML (arXiv Oct 2024) | Hybrid: compress K (low-rank, resident) + offload V (CPU) + sparse reconstruct per step | A100 + host CPU; long-context batch serving | Per-token selection, but policy structure fixed | No (structural K/V asymmetry; landmark scoring) | No | Hard-coded K/V split; selection/reconstruction tax every decode step; GPU batch throughput objective |
| HiFC (Jeong et al.) | 2025 / NeurIPS | Offload (GPU↔NVMe SSD swap, pSLC sequential, GDS) + retain (paged blocks) | GPU + GDS-capable NVMe (exact models UNVERIFIED) | No (scheduler victim swap-in/out; placement policy fixed) | No (assumes SSD tier worth it; endurance/layout optimized, not reload-vs-recompute cost) | No (requires GPU Direct Storage) | DRAM-free GDS path unavailable GPU-less; no recompute/quantize alternative; swap decision not per-block measured vs recompute |
| PagedAttention / vLLM (Kwon et al.) | 2023 / SOSP | Retain (paged allocation, COW sharing) | GPU serving | Allocation-time only | No | No | Utilization mechanism only: no tiering, compression, eviction, or recompute policy; total KV bytes unbounded |
| KIVI (Liu et al.) | 2024 / ICML | Compress (2-bit asymmetric K per-channel / V per-token) + retain | GPU (A100-80GB per secondary summary, PARTIAL) | No (fixed scheme; streaming residual window only) | No (offline analysis of outlier structure) | No (GPU kernels; scheme is portable in principle) | Fixed bit-width for all blocks; per-step dequant tax unaccounted on CPU; no placement/offload/recompute |
| KVQuant (Hooper et al.) | 2024 / NeurIPS (PARTIAL venue) | Compress (non-uniform, pre-RoPE, dense+sparse outliers) + retain | A100-80GB (1M ctx claim) | No | No (offline calibration/sensitivity) | No (CUDA kernels) | Calibration pipeline disproportionate for single-user laptop; fixed post-calibration |
| GEAR (Kang et al.) | 2024 / arXiv + PMLR v262 (PARTIAL) | Compress (quant + low-rank residual + sparse outliers) + retain | GPU | No (fixed decomposition; streaming buffer only) | No | No | 3-component decode cost likely poor on AVX2 at small ctx; fixed scheme |
| QAQ (Cheng et al.) | 2024 arXiv / 2025 ICCV-W | Compress (separate non-uniform K/V, attention-aware) + retain | GPU eval | No ("adaptive" = across K/V sensitivity, decided analytically) | No | No | Static K/V sensitivity rules; no runtime pressure/cost input |
| SnapKV (Li et al.) | 2024 / NeurIPS | Evict (per-head clustered selection from observation window) + retain rest | A100-80GB (380K ctx claim) | One-shot at prompt end | No (attention-importance heuristic) | No | Irreversible eviction; selection blind to future decode tokens and to reload-vs-recompute cost |
| H2O (Zhang et al.) | 2023 / NeurIPS | Evict (heavy-hitters + recent, fixed budget) + retain rest | GPU | Yes (greedy per-step score accumulation) | No (importance scores, fixed budget hyperparameter) | No | Irreversible; per-token score tracking overhead on CPU; budget not derived from measured pressure/costs |
| RDKV (Zhang et al.) | 2026 / arXiv | Hybrid: compress+evict joint bit allocation (FP→0 bits) | GPU HBM decode assumed | No (once, after prefill) | No (rate–distortion weights; bit budget input) | No | One-shot allocation; no offload/recompute; budget-driven, not live-cost-driven |
| TurboQuant (Zandieh et al.) | 2025 / arXiv (venue UNVERIFIED) | Compress (rotation + scalar + QJL residual) + retain | GPU eval; CPU path UNVERIFIED | Per-vector at arrival ("online" quantizer) | No (data-oblivious by design; distortion bounds) | Unverified (dense rotation per vector is a CPU liability to test) | No placement policy; rotation/matvec cost on AVX2 unmeasured in paper |
| llama.cpp `llama_kv_cache` (ggml-org) | Repo/docs, ongoing (no paper) | Retain + compress (static `-ctk/-ctv` at startup) + whole-slot disk save | CPU-first (any OS/CPU incl. AVX2 x86); optional GPU offload | No (types/ctx fixed at launch; prompt-cache reuse within slot) | No | **Yes** | Fixed-policy baseline MOSAIC must beat; no per-block SSD tier, no mid-sequence recompute recovery, no runtime switching (paged-KV redesign only proposed, Discussion #21961) |
| FlexGen (Sheng et al.) | 2023 / ICML (PARTIAL venue) | Hybrid: offload (GPU↔DRAM↔disk) + compress (4-bit) + CPU-delegated compute | Single small GPU (T4 16 GB) + large host RAM/SSD | No (LP solved from assumed costs before run) | Partly (analytical cost model, not live measurement) | No | Offline batch throughput objective (seconds/token acceptable); LP form is prior art MOSAIC must not claim |
| MTDS (Wang et al.) | 2026 / Complex & Intelligent Systems | Hybrid: offload (VRAM→DRAM→SSD) + recompute choice + adaptive eviction to SSD | Edge GPU servers (PCIe; exact eval GPU UNVERIFIED) | At request/prefix-reuse time (prefill), not during decode | **Yes, historical** (recorded load vs recompute latencies per request class) | No (GPU/PCIe framing) | Closest threat: load-vs-recompute from history is published; but no quantize action, request-level granularity, GPU-only costs |
| EVICPRESS (Feng et al.) | 2025 / arXiv (venue UNVERIFIED) | Hybrid: compress + evict placement across tiers, periodic re-placement | GPU serving, tiered storage (exact HW UNVERIFIED) | **Yes (periodic profiling loop)** | **Yes (utility from profiled quality+delay per configuration)** | No | Second-closest threat: periodic measured re-placement is published; but objective = avg TTFT/quality over many reused contexts, GPU tiers, no token-recompute action |
| Stream2LLM (Bachkaniwala et al.) | 2026 / MLSys (arXiv Mar 2026) | Hybrid decision: recompute vs swap (to CPU) on preemption | Prefill/decode-disaggregated GPU serving | Yes (per preemption event) | Partly (**offline-profiled** latency functions `C_recomp` vs `2·C_swap`) | No | Two actions only; offline (not online-updated) profiles; PCIe swap model; authors find cost-based sometimes loses to pure recompute |
| KVSwap (Zhang et al.) | 2025 / arXiv | Offload (full KV on disk) + predict-and-preload critical groups; compact K metadata resident | Jetson Orin AGX unified-memory (GPU+NPU), NVMe/eMMC | Per-layer preload prediction during decode; grouping fixed offline | Partly (device-aware grouping/I/O overlap; group size auto-chosen offline) | Partly (on-device, but CUDA/GPU-centric, built on FlexGen/PyTorch) | Closest on-device SSD prior art; no quantize/recompute choice, no measured multi-action controller, not x86/macOS CPU-only |
| LMCache (Liu et al.) | 2025 / arXiv | Offload (GPU→CPU/disk/remote tiered store) + retain for reuse | Enterprise GPU serving (vLLM/SGLang) | Reuse-time placement; no pressure-driven switching | No (movement/pipelining optimization) | No | Serving-scale tiered store is prior art; no recompute-vs-reload cost choice, no CPU-only mode |
| HCache (Gao et al.) | 2024 / arXiv (PARTIAL) | Recompute-from-activation (hidden states stored instead of KV) + evict KV | GPU serving | At eviction/restore events | No (fixed surrogate-store policy) | No | Surrogate needs engine capture of per-layer activations; storage still ~½ KV; GPU framing |
| HybridServe/CAPTURE (Lee et al.) | 2025 / ICCD (title PARTIAL across versions) | Hybrid: KV blocks + activation-cache blocks (½ bytes), ratio policy; recompute overlapped w/ transfer | Single GPU (+host), FlexGen-class baselines | Ratio/mini-batch policy at scheduling | Partly (model-based balancing of transfer vs recompute) | No | Overlap hides recompute cost under GPU transfer — meaningless single-stream CPU; offline-throughput objective |
| Apt-Serve (Gao et al.) | 2025 / SIGMOD (PACMMOD) | Hybrid: KV + hidden cache; adaptive per-iteration batch/cache assignment | GPU serving (13B–66B) | **Yes (per-iteration runtime optimization)** | Partly (monitored pending-time/memory; SLO objective) | No | Adaptivity targets batch composition/SLO attainment on GPUs, not device-cost placement on one CPU |
| Orca (Yu et al.) | 2022 / OSDI | Retain (worst-case slot reservation) + iteration-level batching | GPU cluster | Per-iteration admission | No | No | No preemption/pressure response at all (by design); multi-GPU batch regime ≠ single-user capacity regime |
| FastServe (Wu et al.) | 2023 arXiv / NSDI'26 (PARTIAL) | Hybrid scheduling + proactive swap (GPU↔host) | GPU (distributed) serving | Yes (token-granular MLFQ preemption; ENST-based swap timing) | Partly (estimated scheduling times; proactive vs reactive swap compared) | No | Proactive swap wins by hiding under other jobs' GPU compute — unavailable single-stream; compares swap modes, not quantize/SSD/recompute jointly |
| Mooncake (Qin et al.) | 2024 arXiv / FAST 2025 (PARTIAL venue) | Hybrid cluster-wide: retain in disaggregated CPU/DRAM/SSD KV pool, replicate hot blocks | GPU cluster (thousands of nodes, Kimi prod.) | Yes (KV-centric scheduling, hot-spot migration) | Partly (SLO/load-aware scheduling; prediction-based rejection) | No | Owns pooled-tier KV at cluster scale; single-laptop hard-RAM regime and CPU recompute costs absent |

## Reading the matrix (what MOSAIC must beat, row by row)

1. **Fixed-policy baselines (must beat on the target Mac):** llama.cpp f16/q8_0/q4_0
   KV at several context sizes; KIVI-style asymmetric quantization if ported.
2. **Rule baselines (must beat, ported faithfully):** MTDS load-vs-recompute rule
   (historical latencies, request/prefix level, adapted to CPU costs);
   Stream2LLM cost comparison `C_recomp` vs reload cost (offline-profiled variant);
   EVICPRESS-style periodic utility re-placement over {retain, quantize, evict, spill}.
3. **Mechanism prior art (must cite, cannot claim):** paged blocks (vLLM), SSD block
   mapping + sequential append (HiFC, KVSwap), grouped disk reads (KVSwap),
   activation/hidden surrogates for cheaper recompute (HCache, HybridServe, Apt-Serve),
   joint evict+quantize allocation (RDKV), importance signals for eviction (SnapKV, H2O).
4. **The empty cell intersection:** rows with Online = Yes **and** Measured-cost = Yes
   **and** CPU-native = Yes **and** Strategy ⊇ {retain, compress, offload, recompute}
   — currently empty. That intersection, on the stated vintage hardware, is the only
   defensible novelty claim (see review §16–17 for the precise statement and caveats).

## Sources

Full URLs per paper are listed in `LITERATURE_REVIEW.md` §18 (Bibliography).
Venue/status PARTIAL or UNVERIFIED cells above are flagged there; re-check primary
pages before external citation.
