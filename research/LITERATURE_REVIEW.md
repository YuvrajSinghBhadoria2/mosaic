# MOSAIC Literature Review — KV-Cache Retention, Compression, Offloading, and Recomputation

**Project:** MOSAIC (Memory-Orchestrated System for Adaptive Inference on CPUs)
**Target platform (project premise, not an external claim):** 2017-era Intel i7 MacBook,
6C/12T, 16 GB RAM, AVX2, macOS, NVMe SSD, no GPU. Single-user, CPU-only inference.
**MOSAIC hypothesis under review:** an *online, cost-aware controller* that dynamically
chooses among (i) retaining KV in RAM, (ii) KV quantization/compression, (iii) SSD
offloading, and (iv) dropping + recomputing a valid prefix can beat fixed KV policies
under changing memory pressure/workloads.

**Research date:** 12 Dec 2026. Sources were found with web search and, for the
core bibliography, verified against arXiv abstract pages, publisher pages
(Springer, PMLR, ACM, NeurIPS), or official repos (`webfetch` of the arXiv abs page
unless stated otherwise).

## Verification convention

- **VERIFIED** — title/authors/date/venue checked on the arXiv abs page, a publisher
  page, or an official venue page.
- **PARTIAL** — bibliographic identity verified; some experimental/architectural
  details below come from search-result snippets of the paper/PDF rather than a
  full-text fetch. Those details are the authors' reported results, not independently
  reproduced here.
- **UNVERIFIED** — explicitly flagged inline. Do not cite these details elsewhere
  without re-checking the primary source.
- No performance number in this review was measured by MOSAIC. Numbers attributed to
  a paper are that paper's own reported results, with the paper URL given.

## Executive conclusion (detail in §16–17)

The *broad* MOSAIC combination — "adaptively choose among retain / compress /
offload / recompute, based on measured cost" — is **not novel in 2025–2026**. At
least five verified neighbours each implement a large part of it: KVPR (profiler +
LP split between recompute and transfer), MTDS (historical-latency load-vs-recompute
choice + adaptive multi-tier eviction), EVICPRESS (periodic profiling, joint
compress+evict placement across tiers), Stream2LLM (cost-model recompute-vs-swap
preemption), and RDKV (joint evict+quantize bit allocation). What none of them does
is the conjunction in §16: a **continuously re-measured, per-block controller during
decode on a GPU-less CPU-only machine**, jointly spanning RAM retention, asymmetric
KV quantization, local NVMe spill, and drop-and-recompute of a valid prefix, under a
hard 16 GB OS-managed memory budget. The defensible contribution is therefore
narrower and empirical: (1) the first (§16 caveat) *measured cost-crossover study*
of those four actions on vintage CPU-only hardware, and (2) an online controller
that beats the best *fixed* policy — and a faithful MTDS/EVICPRESS-style rule —
when memory pressure and workload change mid-session. Claims stronger than that
would contradict the verified prior art below.

---

## 1. LLM in a Flash: Efficient Large Language Model Inference with Limited Memory

- **Title / Authors:** "LLM in a Flash: Efficient Large Language Model Inference
  with Limited Memory" — Keivan Alizadeh, Iman Mirzadeh, Dmitry Belenko,
  S. Karen Khatamifard, Minsik Cho, Carlo C. Del Mundo, Mohammad Rastegari,
  Mehrdad Farajtabar. https://arxiv.org/abs/2312.11514
- **Date / Venue:** arXiv 12 Dec 2023 (v3 30 Jul 2024); ACL 2024 Long Papers,
  pp. 12562–12584. https://aclanthology.org/2024.acl-long.678/
- **Verification:** VERIFIED (arXiv abs + ACL Anthology).
- **Research problem:** Run a model ~2× larger than DRAM by keeping parameters in
  flash (NVMe) and streaming them to DRAM on demand, without naive reload cost on
  every forward pass.
- **Architecture:** Hybrid residency — attention weights kept resident in DRAM,
  FFN weights loaded on demand; a low-rank predictor forecasts which FFN neurons
  a ReLU sparsified layer will activate; a sliding "windowing" cache retains
  recently activated neuron rows; "row-column bundling" stores paired up/down-projection
  rows contiguously in flash so reads are large and sequential.
- **Hardware assumptions:** Apple M1 Max / M2 Ultra (CPU or Metal) and an RTX 4090
  Linux box; single sequence at a time; ~half the model size available in DRAM.
  https://arxiv.org/html/2312.11514v3
- **Optimization strategy:** Reduce bytes transferred (sparsity prediction +
  windowing) and increase effective flash throughput (bundling large contiguous
  reads) — i.e. a hardware-informed cost model for flash, applied to *weights*.
- **Experimental setup:** OPT-6.7B, sparsified Falcon-7B, Persimmon-8B, Phi-2,
  sparsified Llama-2-7B on C4 subsets (128-token prompts, 256 generated tokens);
  CPU/Metal/GPU backends; predictors trained offline (10000 C4 samples, 2 epochs,
  ~4 h on an A100 per the paper text).
- **Limitations:** Single-batch only (authors state this); requires ReLU-sparsified
  models / trained predictors — not applicable to a stock GGUF model unchanged;
  targets weights, not KV cache; Apple-Silicon flash bandwidth (≥6 GiB/s sequential)
  is far above a 2017 Intel MacBook's SSD path.
- **Overlap with MOSAIC:** Methodological, not literal: it is the clearest precedent
  for "build a hardware cost model for the slow tier, then minimize transferred
  bytes and maximize read size." MOSAIC's SSD tier must borrow the bundling lesson
  (block-sized contiguous KV reads) but cannot borrow the predictor/windowing for
  KV, and its tier is KV blocks, not FFN weights.

## 2. KVPR: Efficient LLM Inference with I/O-Aware KV Cache Partial Recomputation

- **Title / Authors:** "KVPR: Efficient LLM Inference with I/O-Aware KV Cache
  Partial Recomputation" — Chaoyi Jiang, Lei Gao, Hossein Entezari Zarch,
  Murali Annavaram. https://arxiv.org/abs/2411.17089
- **Date / Venue:** arXiv 26 Nov 2024 (v2 4 Jun 2025); ACL 2025 Findings
  (arXiv page comment; https://aclanthology.org/2025.findings-acl.997/).
- **Verification:** VERIFIED (arXiv abs fetched; ACL Anthology page).
- **Research problem:** KV offloaded to CPU RAM makes decode PCIe-bound; fully
  overlapping transfer with GPU compute gets harder as KV grows and GPUs get faster.
- **Architecture:** Three modules — a *profiler* (input characteristics + measured
  PCIe bandwidth / GPU speed), a *scheduler* that solves a linear program for the
  optimal split point `l` (first `l` tokens' activations are transferred first and
  their KV recomputed on GPU while the remaining KV streams over PCIe), and a
  *runtime* with CUDA-stream overlap, double buffering, pinned memory, and a
  fine-grained MHA pipeline that loads W_K/W_V first. Two schedules: row-by-row
  (latency) and column-by-column (throughput).
- **Hardware assumptions:** NVIDIA A100 40 GB, PCIe 4.0 x16 (~32 GB/s), AMD EPYC
  64-core CPU. OPT-6.7B/13B/30B; prompts 256–1024 tokens.
- **Optimization strategy:** Choose the recompute-vs-transfer split by solving
  `min_l [ activation_transfer_time + max(recompute_time(l), transfer_time) ]`
  per layer — an explicitly *measured-cost* decision, but profiled **once**.
- **Experimental setup:** Latency vs DeepSpeed Inference / HF Accelerate;
  throughput vs FlexGen. Authors report up to 35.8% lower decoding latency and
  46.2% higher throughput vs their baselines (abstract). Code:
  https://github.com/chaoyij/KVPR
- **Limitations (authors' own):** profiling only at inference start, assuming static
  hardware ("dynamic profiling and runtime adaptive optimization" listed as future
  work); single-GPU / data-parallel only; KV from disk/network explicitly not
  considered.
- **Overlap with MOSAIC:** High conceptually. KVPR already implements "profiler →
  compute optimal recompute fraction → overlap." MOSAIC differs in (a) no GPU/PCIe —
  both recompute and SSD reload compete for the *same CPU cores*, so overlap is not
  free; (b) MOSAIC must re-profile *online* as costs drift, which KVPR's authors
  explicitly defer; (c) MOSAIC adds quantization and eviction actions KVPR lacks.

## 3. CacheGen: KV Cache Compression and Streaming for Fast Large Language Model Serving

- **Title / Authors:** "CacheGen: KV Cache Compression and Streaming for Fast
  Large Language Model Serving" — Yuhan Liu, Hanchen Li, Yihua Cheng, Siddhant Ray,
  Yuyang Huang, Qizheng Zhang, Kuntai Du, Jiayi Yao, Shan Lu, Ganesh
  Ananthanarayanan, Michael Maire, Henry Hoffmann, Ari Holtzman, Junchen Jiang.
  https://arxiv.org/abs/2310.07240
- **Date / Venue:** arXiv 11 Oct 2023 (v6 19 Jul 2024); ACM SIGCOMM 2024.
- **Verification:** VERIFIED (arXiv abs fetched).
- **Research problem:** Reusing a shared context's KV cache over a network is
  bandwidth-bound; the fetch delay dominates TTFT.
- **Architecture:** A custom tensor encoder (layer-/channel-wise quantization,
  delta encoding exploiting token-to-token similarity, arithmetic coding into
  bitstreams, GPU-side decode) plus an adaptive streaming layer that varies
  compression level *per part of the KV cache* as available bandwidth changes.
- **Hardware assumptions:** GPU serving with network-fetched context KV; the
  bottleneck modelled is network bandwidth, not local RAM capacity.
- **Optimization strategy:** Compress for transmission only (tensor format need not
  be preserved in transit), adapt compression to measured/observed bandwidth to
  trade size vs quality vs delay. Authors report 3.5–4.3× smaller KV and
  3.2–3.7× lower fetch+process delay vs prior KV-reuse systems (abstract).
- **Experimental setup:** Popular LLMs/datasets for context reuse (details in paper;
  exact GPU model **UNVERIFIED** from the abs page alone).
- **Limitations:** Optimizes transmission, not local residency; assumes a fetch
  happens once per reuse — it does not decide retain-vs-quantize-vs-spill-vs-recompute
  for a locally generated, continuously growing KV cache; quality loss is accepted
  as the price of bandwidth adaptation.
- **Overlap with MOSAIC:** The "adapt compression level per segment to measured
  bandwidth" idea maps directly onto MOSAIC's "adapt per block to measured SSD/CPU
  cost," and its encoder shows delta+entropy coding beats plain quantization for
  *storage* size. But CacheGen's decision variable is network bandwidth; MOSAIC's
  is local memory pressure. Any claim that CacheGen-style per-segment adaptation
  is new would be false.

## 4. ShadowKV: KV Cache in Shadows for High-Throughput Long-Context LLM Inference

- **Title / Authors:** "ShadowKV: KV Cache in Shadows for High-Throughput
  Long-Context LLM Inference" — Hanshi Sun, Li-Wen Chang, Wenlei Bao, Size Zheng,
  Ningxin Zheng, Xin Liu, Harry Dong, Yuejie Chi, Beidi Chen.
  https://arxiv.org/abs/2410.21465
- **Date / Venue:** arXiv 28 Oct 2024 (v3 25 Apr 2025); ICML 2025 (PMLR v267,
  pp. 57355–57373). https://proceedings.mlr.press/v267/sun25b.html
- **Verification:** VERIFIED (arXiv abs + PMLR).
- **Research problem:** Long-context KV footprint + per-token KV reads kill
  throughput; sparse-attention methods either don't shrink memory enough or pay
  CPU-offload latency.
- **Architecture:** Asymmetric split — keep a *low-rank (SVD) representation of K*
  plus chunk "landmarks" on GPU, offload *V* to CPU. Decode computes approximate
  scores from landmarks, selects top-k chunks, reconstructs only those K/V pairs
  on the fly ("shadow" reconstruction), with poorly approximated tokens kept as
  exact outliers. Temporal locality is exploited to rebuild fewer pairs.
- **Hardware assumptions:** Single A100 GPU (+ host CPU over PCIe); batch throughput
  is the objective. Models: Llama-3.1-8B, GLM-4-9B-1M, Yi-9B-200K, Phi-3-Mini-128K,
  Qwen2-7B-128K etc.; RULER / LongBench / Needle-in-a-Haystack.
- **Optimization strategy:** Fixed structural policy (K compressed+resident,
  V offloaded, per-step sparse reconstruction). Authors report up to 6× larger
  batch size and 3.04× throughput on A100 at par accuracy.
- **Limitations:** The K/V asymmetry is hard-coded, not cost-chosen; reconstruction
  and selection are paid *every decode step*; designed for GPU batch serving —
  on a single-stream CPU the landmark scoring pass itself competes with decode;
  no SSD tier, no recomputation, no online cost adaptation.
- **Overlap with MOSAIC:** Demonstrates that offload+compress can be combined
  *per tensor*, which MOSAIC must cite. It also warns MOSAIC: a policy that pays a
  selection/reconstruction cost per token can lose to simply keeping KV resident.

## 5. HiFC: High-efficiency Flash-based KV Cache Swapping for Scaling LLM Inference

- **Title / Authors:** "HiFC: High-efficiency Flash-based KV Cache Swapping for
  Scaling LLM Inference" — Inho Jeong, Sunghyeon Woo, Sol Namkung, Dongsuk Jeon.
  https://papers.nips.cc/paper_files/paper/2025/hash/4431224d3762aa655f0aee4eaf04ff16-Abstract-Conference.html
- **Date / Venue:** NeurIPS 2025 (39th). DOI 10.52202/085713-1587 (publisher page).
- **Verification:** VERIFIED (NeurIPS proceedings page/PDF + poster page:
  https://neurips.cc/virtual/2025/poster/116008). Exact GPU/SSD models in the
  evaluation are **UNVERIFIED** here (not on the abstract page).
- **Research problem:** vLLM swaps overflow KV to host DRAM (expensive); naive SSD
  offload through CPU/DRAM is bandwidth-bound and write-amplifying.
- **Architecture:** Extends vLLM's block allocator with flash-cache (FC) blocks.
  Three parts: (1) FC block allocator mapping KV blocks directly to SSD blocks;
  (2) flash-aware block management — append-only sequential writes confined to the
  SSD's pseudo-SLC (pSLC) region to cut write amplification (authors report ~1.02×)
  and improve endurance up to 8×; (3) a GPU-Direct-Storage (GDS) engine with
  4 KB-aligned tensor buffers and multi-threaded I/O, bypassing host DRAM.
- **Hardware assumptions:** GPU with GDS-capable NVMe; long-context workloads
  (e.g. NarrativeQA). Authors report throughput comparable to DRAM swapping and
  4.5× lower 3-year memory-expansion cost (abstract).
- **Optimization strategy:** Make the SSD tier fast enough that the *only* policy
  needed is victim-sequence swap-out/swap-in at block granularity. No recompute or
  quantization choice.
- **Limitations:** Requires GDS (a GPU feature) — inapplicable to a GPU-less Mac;
  swap decision is scheduler-driven, not a per-block measured comparison against
  recomputation; assumes SSD-resident KV is worth keeping (no eviction-to-recompute
  escape hatch); pSLC region is a fixed slice of the drive.
- **Overlap with MOSAIC:** This is the strongest verified prior art for "SSD as a
  KV tier with block mapping." MOSAIC's SSD design (block size, sequential append,
  alignment) will inevitably resemble HiFC's; MOSAIC's difference is that on macOS
  CPU-only the path is necessarily CPU→page-cache→SSD, so HiFC's headline mechanism
  (DRAM-free GDS) cannot be reused, and MOSAIC must *choose* when SSD loses to
  recompute rather than always swapping.

## 6. PagedAttention / vLLM

- **Title / Authors:** "Efficient Memory Management for Large Language Model
  Serving with PagedAttention" — Woosuk Kwon, Zhuohan Li, Siyuan Zhuang, Ying Sheng,
  Lianmin Zheng, Cody Hao Yu, Joseph E. Gonzalez, Hao Zhang, Ion Stoica.
  https://arxiv.org/abs/2309.06180
- **Date / Venue:** arXiv 12 Sep 2023; ACM SOSP 2023, pp. 611–626.
  doi:10.1145/3600006.3613165.
- **Verification:** VERIFIED (arXiv ID + SOSP citation corroborated by multiple
  secondary sources; the SOSP proceedings page itself was not fetched —
  bibliographic PARTIAL for venue pagination).
- **Research problem:** Contiguous, max-length KV reservation wastes 60–80% of
  memory to fragmentation/reservation in serving systems.
- **Architecture:** OS-style paging for KV: fixed-size blocks (16 tokens by default
  in vLLM) allocated on demand from a GPU pool, per-sequence block tables,
  copy-on-write sharing of blocks across sequences (parallel sampling, prefix
  sharing), and a fused attention kernel that reads non-contiguous blocks.
  Authors report <4% waste vs 20.4–38.2% utilization for prior systems, and
  2–4× (up to 24× long-sequence) throughput vs FasterTransformer/Orca-era baselines.
- **Hardware assumptions:** GPU serving; the win is utilization, not fewer bytes.
- **Optimization strategy:** On-demand block allocation + sharing. The original
  paper has **no** compression, offloading, eviction, or recomputation policy.
- **Limitations:** Block-table indirection costs kernel efficiency; nothing in the
  design bounds total KV bytes — at fixed RAM, paging alone still OOMs; it is a
  layout/allocation mechanism, not a tiering policy.
- **Overlap with MOSAIC:** MOSAIC needs exactly this substrate (block tables,
  refcounted shared prefix blocks) to make per-block tier decisions cheap, but
  PagedAttention itself contributes no decision logic. Note on later vLLM:
  secondary sources report vLLM V1 made *recomputation* the default preemption
  mode (swap deprecated except multi-sequence/beam) because on GPUs recompute is
  usually cheaper than PCIe swap — **UNVERIFIED** against current vLLM docs in this
  review; check https://docs.vllm.ai before citing. Either way, that later default
  is a GPU-contingent heuristic, precisely what MOSAIC must replace with
  CPU-measured costs (on a slow CPU, recompute is *not* obviously cheap).

## 7. KV-cache quantization and eviction (the compression/eviction family)

### 7a. KIVI

- **Title/Authors:** "KIVI: A Tuning-Free Asymmetric 2bit Quantization for KV
  Cache" — Zirui Liu, Jiayi Yuan, Hongye Jin, Shaochen Zhong, Zhaozhuo Xu,
  Vladimir Braverman, Beidi Chen, Xia Hu. https://arxiv.org/abs/2402.02750
- **Date/Venue:** arXiv Feb 2024; ICML 2024 (PMLR 235). **VERIFIED.**
- **Problem/Strategy:** Keys have per-channel outliers, values per-token outliers.
  KIVI quantizes K per-channel and V per-token to 2 bits, tuning-free, with a
  full-precision residual window for the most recent tokens (grouped streaming).
  Authors report 2.6× lower peak memory (weights+KV), up to 4× batch, 2.35–3.47×
  throughput on Llama/Mistral vs FP16; Falcon-7B (MQA, single KV head) needs 4-bit
  to avoid visible loss.
- **Hardware:** A100-80GB experiments (secondary summary; **PARTIAL**).
- **Limitations:** Fixed bit-width policy chosen offline per model family; no
  tiering — everything resident, just narrower; dequantize cost paid per decode step.
- **MOSAIC overlap:** The K-per-channel/V-per-token asymmetry is the baseline
  quantizer MOSAIC would start from; llama.cpp's independent `--cache-type-k/v`
  (§9) is a coarser version of the same insight. KIVI kills any claim that
  "asymmetric K/V quantization for CPU RAM savings" is new.

### 7b. KVQuant

- **Title/Authors:** "KVQuant: Towards 10 Million Context Length LLM Inference
  with KV Cache Quantization" — Coleman Hooper, Sehoon Kim, Hiva Mohammadzadeh,
  Michael W. Mahoney, Yakun Sophia Shao, Kurt Keutzer, Amir Gholami.
  https://arxiv.org/abs/2401.18079
- **Date/Venue:** arXiv 31 Jan 2024 (v6 May 2025); NeurIPS 2024 (repo/venue
  listings). **VERIFIED** bibliography; venue **PARTIAL** (GitHub repo tag).
- **Problem/Strategy:** Per-channel pre-RoPE key quantization (RoPE mixes outlier
  channels), sensitivity-weighted non-uniform datatypes, per-vector dense-and-sparse
  outlier isolation, custom CUDA kernels. Authors report <0.1 perplexity degradation
  at 3 bits on WikiText-2/C4 and LLaMA-7B at 1M context on one A100-80GB.
- **Limitations:** Requires offline calibration/sensitivity analysis; CUDA-centric;
  fixed scheme after calibration — no runtime adaptation to pressure.
- **MOSAIC overlap:** Shows the quality ceiling of calibrated quantization; also
  shows its cost (calibration pipeline) is disproportionate for a single-user
  vintage laptop. MOSAIC should benchmark against KVQuant-style quality if it
  claims a quantization tier, or explicitly scope to calibration-free schemes.

### 7c. GEAR

- **Title/Authors:** "GEAR: An Efficient KV Cache Compression Recipe for
  Near-Lossless Generative Inference of LLM" (arXiv) — Hao Kang, Qingru Zhang,
  Souvik Kundu, Geonhwa Jeong, Zaoxing Liu, Tushar Krishna, Tuo Zhao.
  https://arxiv.org/abs/2403.05527 ; PMLR version titled "GEAR: An Efficient Error
  Reduction Framework for KV Cache Compression in LLM Inference,"
  https://proceedings.mlr.press/v262/kang24a.html
- **Date/Venue:** arXiv 8 Mar 2024 (v4 Sep 2024); PMLR v262 listing. Venue name
  for v262 **UNVERIFIED** here.
- **Problem/Strategy:** Uniform low-bit quantization compounds error autoregressively.
  GEAR = ultra-low-bit quantizer for the bulk + low-rank matrix for quantization
  residual + sparse matrix for outliers (+ streaming buffer; "GEAR-L" lite variant).
  Authors report near-lossless 4-bit, up to 24.42% accuracy gain over SOTA baselines
  at 2-bit, and up to ~2.3–2.4× peak-memory reduction.
- **Limitations:** Three-component decode cost; GPU kernels; fixed decomposition.
- **MOSAIC overlap:** On CPU, GEAR's low-rank+sparse correction is likely *slower*
  than the bytes it saves at small context — a useful negative hypothesis MOSAIC
  can test cheaply. It also raises the quality bar: "2-bit KV" claims must say
  whether they mean KIVI-style asymmetry or GEAR-style correction.

### 7d. QAQ

- **Title/Authors:** "QAQ: Quality Adaptive Quantization for LLM KV Cache" —
  Wen Cheng, Shichen Dong, Jiayu Qin, Wei Wang. https://arxiv.org/abs/2403.04643
- **Date/Venue:** arXiv 7 Mar 2024; ICCV 2025 Workshops (CVF open-access page).
  **VERIFIED.**
- **Problem/Strategy:** K and V have different quantization sensitivities
  (theory-driven), so QAQ uses separate non-uniform strategies for K vs V plus
  outlier handling and an attention-aware component. Authors report up to 10× KV
  compression with negligible quality impact.
- **Limitations:** "Adaptive" here means adaptive *across K/V and sensitivity*,
  decided from analysis — not an online controller reacting to memory pressure,
  measured SSD cost, or changing workloads.
- **MOSAIC overlap:** Name collision risk: MOSAIC must not describe QAQ-style
  static K/V sensitivity as its own adaptivity. QAQ is a quantizer; MOSAIC is (or
  must be) a *placement* controller that may invoke such quantizers.

### 7e. SnapKV

- **Title/Authors:** "SnapKV: LLM Knows What You are Looking for Before Generation"
  — Yuhong Li, Yingbing Huang, Bowen Yang, Bharat Venkitesh, Acyr Locatelli,
  Hanchen Ye, Tianle Cai, Patrick Lewis, Deming Chen. https://arxiv.org/abs/2404.14469
- **Date/Venue:** arXiv 22 Apr 2024; NeurIPS 2024 poster. **VERIFIED.**
- **Problem/Strategy:** Each head's future attention pattern is predictable from an
  "observation window" at the prompt's end. SnapKV clusters/selects the important
  KV positions per head *before generation* and evicts the rest. Authors report
  up to 380K context on one A100-80GB (HF implementation) with negligible
  Needle-in-a-Haystack loss.
- **Limitations:** Selection is made once, from the prompt; newer tokens keep
  arriving during decode (needs a window policy on top); eviction is irreversible —
  there is no "spill to SSD and reload if needed" recovery; GPU-oriented.
- **MOSAIC overlap:** SnapKV is the quality-safe way to *evict*, and MOSAIC's
  action set should include it as the eviction candidate. But its one-shot prompt
  selection is not an online pressure-driven controller, and its evictions cannot
  be undone by an SSD reload — a strict disadvantage vs MOSAIC's spill action that MOSAIC
  can exploit in evaluation.

### 7f. H2O (Heavy-Hitter Oracle)

- **Title/Authors:** "H₂O: Heavy-Hitter Oracle for Efficient Generative Inference
  of Large Language Models" — Zhenyu Zhang et al. https://arxiv.org/abs/2306.14048
- **Date/Venue:** arXiv Jun 2023; NeurIPS 2023. **VERIFIED** (arXiv + venue
  corroborated).
- **Problem/Strategy:** Attention is >95% sparse and accumulated scores are
  power-law; retaining heavy hitters + recent tokens under a fixed budget
  (formulated as submodular maximization, greedy policy) preserves quality.
  Authors report ~20% cache budget at parity on their benchmarks.
- **Limitations:** Score accumulation must be tracked per token/head during decode
  (non-trivial overhead on CPU); budget is a fixed hyperparameter; evicted KV is
  gone (same irreversibility as SnapKV); GPU eval.
- **MOSAIC overlap:** H2O/SnapKV define the "importance" signal MOSAIC would need
  to rank blocks for spill/evict. Neither work connects importance to *measured
  reload-vs-recompute cost* — that connection is MOSAIC's to make or lose.

### 7g. Joint evict+quantize allocation: RDKV (2026)

- **Title/Authors:** "RDKV: Rate-Distortion Bit Allocation for Joint Eviction and
  Quantization of the KV Cache" — Junkai Zhang, Hang Guo, Luca Benini, Yawei Li.
  https://arxiv.org/abs/2605.08317
- **Date/Venue:** arXiv 8 May 2026. No venue on abs page. **VERIFIED** (arXiv fetched).
- **Problem/Strategy:** Eviction (0 bits) and quantization (b bits) are end-points
  of one allocation curve. RDKV derives per-token/channel distortion weights from
  attention computation and allocates bit-widths (FP→0) by reverse water-filling
  under a bit budget, applied **once after prefill**. Authors report 97.81% of
  full-cache accuracy at 2.48% retention on LongBench and 4.5× decode speedup vs
  full-cache FlashAttention-2 at 128K (abstract).
- **Limitations:** One-shot allocation after prefill; budget-driven, not
  pressure-/cost-driven at runtime; HBM-resident decode assumed; no offload/recompute.
- **MOSAIC overlap:** Directly refutes "jointly choosing eviction and quantization
  is novel." MOSAIC's remaining distinction vs RDKV is *when* and *why* bits are
  reallocated (online, from measured costs under RAM pressure) and the wider action
  set (SSD spill + prefix recompute).

## 8. TurboQuant (2025) — a CPU-relevant quantizer?

- **Title/Authors:** "TurboQuant: Online Vector Quantization with Near-optimal
  Distortion Rate" — Amir Zandieh, Majid Daliri, Majid Hadian, Vahab Mirrokni.
  https://arxiv.org/abs/2504.19874
- **Date/Venue:** arXiv 28 Apr 2025. Venue **UNVERIFIED** (abs page lists no venue;
  secondary sources claim ICLR 2026 — do not cite as ICLR without checking).
- **Verification:** VERIFIED via arXiv abs fetch.
- **Problem/Strategy:** Quantize high-dimensional vectors near the information-theoretic
  distortion bound, data-obliviously (no calibration): random rotation → per-coordinate
  optimal scalar quantization, plus a 1-bit QJL residual stage for unbiased inner
  products. Authors report absolute quality neutrality at 3.5 bits/channel and
  marginal degradation at 2.5 bits for KV cache (abstract).
- **Hardware:** GPU-oriented evaluation; no CPU/AVX2 kernel evidence was found in
  this review (**UNVERIFIED** whether a fast CPU path exists).
- **Limitations for MOSAIC:** The random rotation is a dense matvec per vector —
  on a 2017 AVX2 CPU that cost is charged on *every quantize/dequantize*, i.e. per
  decode step for resident quantized KV. Whether rotation+scalar beats KIVI-style
  grouped quantization in *wall-clock on AVX2* is an open empirical question, not
  settled by the paper's distortion bound.
- **MOSAIC overlap:** TurboQuant is the strongest *calibration-free* quantizer
  candidate for a CPU tier (no offline calibration needed fits MOSAIC's setting),
  and its "online" (streaming, per-vector) property matches MOSAIC's incremental
  decode. But "online" in TurboQuant means per-vector-at-arrival, not
  controller-level adaptation to memory pressure. MOSAIC may adopt it as an action;
  it cannot claim it as its contribution.

## 9. CPU-native baseline: llama.cpp KV cache (`llama_kv_cache`)

- **Identity:** `llama.cpp` (ggml-org), a C/C++ inference engine with a CPU-first
  design and optional GPU offload. No peer-reviewed paper was found; the repo/docs
  are the source. https://github.com/ggml-org/llama.cpp
- **Verification:** PARTIAL — features below corroborated by multiple secondary
  sources quoting the repo (server README, DeepWiki code summaries) and GitHub
  discussion #21961 (paged/block KV design proposal, Phase 1, Apr 2026). Exact
  flag defaults are version-dependent: **check the locally built binary's
  `--help`/README before relying on any default.**
- **Relevant mechanisms:**
  - Independent K/V cache types: `-ctk/--cache-type-k`, `-ctv/--cache-type-v`
    (f16 default; q8_0/q4_0/q4_1/iq4_nl/q5_0/q5_1 etc.), quantized V requiring
    FlashAttention in some builds. Types are fixed **at startup** — there is no
    runtime re-quantization or tier migration.
  - `llama_kv_cache` sequence ops: `seq_rm` (remove range), `seq_cp` (copy range
    between sequences), `seq_keep`, `seq_add`, `seq_div`; unified KV buffer
    (`--kv-unified`, default when slot count is auto) vs per-sequence buffers;
    prompt-cache reuse on the same slot (`--cache-prompt`); slot state
    save/load to disk (`--slot-save-path`) — whole-slot only, not per-block tiers.
  - OS-level residency: `--mmap` (default; file-backed pages, OS may page out
    under pressure) vs `--mlock`/`--no-mmap` (pin in RAM). `-kvo/-nkvo` toggles
    GPU KV offload — meaningless-to-harmful on a GPU-less Mac.
  - A paged/block KV cache with copy-on-write prefix sharing is under design
    discussion (Discussion #21961, Phase 1) — **UNVERIFIED as shipped behaviour**;
    do not assume it exists in the MOSAIC target build.
- **Limitations vs MOSAIC:** llama.cpp today offers exactly the *fixed* policies
  MOSAIC wants to beat: choose a cache type and context size at launch, keep
  everything in RAM (possibly OS-swapped), reuse prefix only within a slot. It has
  no per-block SSD tier, no recomputation of evicted middle segments, and no
  cost-based switching.
- **Overlap with MOSAIC:** This is both the substrate and the baseline. A credible
  MOSAIC must (a) beat tuned fixed llama.cpp configurations (f16/q8_0/q4_0 ×
  context size) on the target machine, and (b) state precisely which
  `llama_kv_cache` version/APIs it builds on, since the paged-KV work is in flux.

## 10. FlexGen — the origin of measured-cost offloading schedules

- **Title/Authors:** "FlexGen: High-Throughput Generative Inference of Large
  Language Models with a Single GPU" — Ying Sheng, Lianmin Zheng, Binhang Yuan,
  Zhuohan Li, Max Ryabinin, Daniel Y. Fu, Zhiqiang Xie, Beidi Chen, Clark Barrett,
  Joseph E. Gonzalez, Percy Liang, Christopher Ré, Ion Stoica, Ce Zhang.
  https://arxiv.org/abs/2303.06865
- **Date/Venue:** arXiv 13 Mar 2023 (v2 Jun 2023). ICML 2023 is widely reported
  (**PARTIAL**: venue not stated on the arXiv abs page fetched here).
- **Problem/Strategy:** Maximize *offline batch throughput* on one small GPU by
  aggregating GPU+CPU DRAM+disk and solving an LP over computation schedule,
  tensor placement (weights/activations/KV), and computation delegation, using an
  analytical cost model; zig-zag block scheduling amortizes weight loads; weights
  and KV compressed to 4 bits. Authors report OPT-175B at ~1 token/s on a 16 GB T4
  (effective batch 144) vs DeepSpeed/HF baselines.
- **Limitations:** Latency-insensitive offline throughput is the objective —
  per-token latency is seconds; LP is solved from assumed bandwidths/model, not
  continuously measured; GPU-centric PCIe/NVMe path.
- **MOSAIC overlap:** FlexGen is prior art for "LP over placement with a cost model"
  (cf. KVPR §2). MOSAIC cannot claim LP-based placement as new; its claim must rest
  on *online measured* costs and the CPU-only action set, not on optimization form.

## 11. Multi-tier dynamic KV storage, 2025–2026 (the closest neighbours)

### 11a. MTDS — selective load-vs-recompute from historical latency

- **Title/Authors:** "Multi-tier dynamic storage of KV cache for LLM inference
  under resource-constrained conditions" — Junliang Wang, Jiaqi Hu, Qingping Cao,
  Yuanrui Zhu, Xiancheng Lin. https://link.springer.com/article/10.1007/s40747-025-02200-4
- **Date/Venue:** *Complex & Intelligent Systems*, published 27 Jan 2026 (Vol. 12,
  Art. 104). **VERIFIED** (publisher page fetched; full text read).
- **Problem/Strategy:** Edge GPUs (limited VRAM/DRAM, PCIe contention) — reloading
  KV from DRAM/SSD can cost *more* than recomputing it. MTDS (VRAM→DRAM→SSD):
  (1) a *Selective KV Cache Loader* that records per-request load and recompute
  latencies and picks Policy #1 full-load / #2 partial-load+#incremental-prefill /
  #3 no-load (full recompute), using historical data with a theoretical fallback;
  (2) dynamic storage-access control prioritizing GPU→DRAM offloads by predicted
  hit probability; (3) adaptive hierarchical (two-level) eviction DRAM→SSD by
  utilization thresholds instead of fixed LRU. Authors report >25% lower TTFT and
  >20% higher active-tier hit rate vs conventional cloud-style offloading.
- **Hardware:** Edge GPU servers (LLaMA-8B-class, e.g. A10 discussed in paper);
  exact eval GPUs **UNVERIFIED** here (results section not read in full).
- **Limitations:** GPU/PCIe framing throughout; decisions are at *request/prefix
  reuse* time (prefill/TTFT), not per-block during decode; no quantization action;
  cost history is per-request-type latency, not a continuously updated device model;
  thresholds (`V0/V1/V2`, `U1/U2`) are design constants.
- **MOSAIC overlap:** **Highest threat to MOSAIC's headline claim.** "Measure load
  time vs recompute time historically and choose" is MTDS's core mechanism, in
  print, Jan 2026. MOSAIC's only remaining distinctions are: CPU-only (no PCIe),
  during-decode per-block granularity, quantization in the action set, and
  *online re-measurement under drifting pressure* rather than request-class history.

### 11b. EVICPRESS — periodic profiling, joint compress+evict across tiers

- **Title/Authors:** "EVICPRESS: Joint KV-Cache Compression and Eviction for
  Efficient LLM Serving" — Shaoting Feng, Yuhan Liu, Hanchen Li, Xiaokun Chen,
  Samuel Shen, Kuntai Du, Zhuohan Gu, Rui Zhang, Yuyang Huang, Yihua Cheng,
  Jiayi Yao, Qizheng Zhang, Ganesh Ananthanarayanan, Junchen Jiang.
  https://arxiv.org/abs/2512.14946
- **Date/Venue:** arXiv 16 Dec 2025. No peer-reviewed venue verified (an OpenReview
  page exists; status **UNVERIFIED**).
- **Problem/Strategy:** Prior work evicts *or* compresses; EVICPRESS jointly
  optimizes both across storage tiers per context, using a unified utility function
  over (generation quality, loading delay). A profiling module *periodically*
  updates utility scores for all eviction–compression configurations; a heuristic
  then rearranges caches across tiers to maximize total utility. Authors report up
  to 2.19× faster TTFT at equivalent quality across 12 datasets / 5 models (abstract).
- **Hardware:** GPU serving with tiered storage (GPU→down-tier placement for prefix
  reuse). Exact hardware **UNVERIFIED** from abs page.
- **Limitations:** Objective is average TTFT/quality over *many cached contexts*
  (prefix-reuse serving), not single-stream decode under a hard RAM cap; recompute-
  from-tokens is the eviction fallback cost inside the utility, not a first-class
  measured action with prefix-validity constraints; GPU/PCIe costs.
- **MOSAIC overlap:** **Second-highest threat.** "Periodically profile → re-place
  KV across tiers by a quality/delay utility" is EVICPRESS's mechanism verbatim at
  system level. MOSAIC must either differentiate on CPU-only during-decode
  granularity + recompute action, or explicitly position itself as "EVICPRESS-style
  utility control, instantiated and evaluated where EVICPRESS cannot run: a
  GPU-less 16 GB laptop." Evaluation must include an EVICPRESS-style periodic
  utility baseline, or reviewers will.

### 11c. Stream2LLM — cost-model choice between recompute and swap

- **Title/Authors:** "Stream2LLM: Overlap Context Streaming and Prefill for
  Reduced Time-to-First-Token (TTFT)" — Rajveer Bachkaniwala, Chengqi Luo,
  Richard So, Divya Mahajan, Kexin Rong. https://arxiv.org/abs/2604.16395
- **Date/Venue:** arXiv 29 Mar 2026 (v3 May 2026); MLSys 2026 (arXiv comment +
  proceedings PDF). **VERIFIED** (arXiv abs fetched).
- **Problem/Strategy:** Streaming/retrieved context arrives incrementally while
  requests contend for GPU memory. Stream2LLM decouples scheduling from resource
  acquisition and, on allocation failure, preempts the lowest-priority request
  choosing **recompute vs swap-to-CPU by a hardware cost model**:
  `C_recomp(r)` vs `2·C_swap(r)` (bidirectional PCIe transfer), with both latency
  functions *profiled offline per platform* (paper §4.3). Longest-common-prefix
  invalidation avoids stale-cache recomputation for updated inputs. Authors report
  up to 11× TTFT improvement from streaming; cost-based eviction wins on some
  workloads and loses to pure recompute on others (paper §6) — i.e. no fixed policy
  dominates, which is MOSAIC's premise stated by others.
- **Hardware:** Pre-fill/decode-disaggregated GPU serving.
- **Limitations:** Two actions only (recompute/swap); costs profiled *offline*, not
  updated online as load/thermals/pressure drift; GPU PCIe swap cost model does not
  transfer to CPU SSD reads; multi-tenant scheduling is the problem, not single-user
  memory-capacity decode.
- **MOSAIC overlap:** Stream2LLM is prior art for the exact decision MOSAIC proposes
  ("pick recompute vs offload by measured cost") and for the premise that the winner
  flips with workload/hardware. MOSAIC's delta: online (not offline) profiling,
  four actions (adds quantize + retain), and CPU-only costs where recompute and
  reload contend for the same cores/SSD queues.

### 11d. KVSwap — disk-aware KV on unified-memory devices

- **Title/Authors:** "KVSwap: Disk-aware KV Cache Offloading for Long-Context
  On-device Inference" — Huawei Zhang, Chunwei Xia, Zheng Wang.
  https://arxiv.org/abs/2511.11907
- **Date/Venue:** arXiv 14 Nov 2025 (v2 Dec 2025). No venue on abs page. **VERIFIED.**
- **Problem/Strategy:** On-device (unified CPU/GPU/NPU memory) systems cannot use
  GPU→CPU offload; disk bandwidth is 1–2 orders below memory bandwidth and small
  (512 B) KV reads waste >94% of peak bandwidth. KVSwap stores the *full* KV on
  disk, keeps only compact K metadata in memory to predict critical entry groups
  per layer, preloads grouped entries (group size aligned to device block size,
  auto-chosen offline), and overlaps disk I/O with compute. Built on FlexGen/PyTorch.
  Evaluated on Jetson Orin AGX (unified RAM, NVMe 1.8 GB/s / eMMC 250 MB/s):
  authors report sustained throughput under tight memory budgets where FlexGen/
  InfiniGen/Loki collapse to ≤1.9 tok/s on NVMe.
- **Limitations:** Still a Jetson *GPU* system (CUDA graph/tensor path), not
  CPU-only x86; strategy is prediction+grouping, not a multi-action measured-cost
  controller (no quantization tier, no recompute alternative — disk reload of
  predicted groups is the only recovery); group size chosen offline per device.
- **MOSAIC overlap:** Closest "SSD KV on a small device" prior art. It refutes
  "put KV on local NVMe with compact in-RAM metadata and grouped reads" as a novel
  idea. MOSAIC's delta must be the controller (choose spill vs recompute vs quantize
  per block from live measurements), demonstrated CPU-only on macOS/AVX2.

### 11e. LMCache — production tiered KV layer

- **Title/Authors:** "LMCache: An Efficient KV Cache Layer for Enterprise-Scale
  LLM Inference" — Yuhan Liu, Yihua Cheng, Jiayi Yao, Yuwei An, Xiaokun Chen,
  Shaoting Feng, Yuyang Huang, Samuel Shen, Rui Zhang, Kuntai Du, Junchen Jiang.
  https://arxiv.org/abs/2510.09665
- **Date/Venue:** arXiv 8 Oct 2025 (v2 Dec 2025). **VERIFIED** (arXiv fetched).
- **Problem/Strategy:** Extract KV from vLLM/SGLang GPU memory into a shared
  CPU/disk/remote tiered store for cross-engine/cross-query reuse and PD
  disaggregation; batched movement + compute/I/O pipelining; modular connector.
  Authors report up to 15× throughput combined with vLLM on multi-round/document
  workloads.
- **Limitations:** Enterprise GPU serving; placement is reuse-driven (prefix
  caching across requests), not pressure-driven during a single decode; no
  recompute-vs-reload cost choice; no CPU-only mode.
- **MOSAIC overlap:** Engineering prior art for tiered KV movement/placement APIs.
  MOSAIC should not claim "tiered KV store" novelty; LMCache (and Mooncake, §13)
  own that at serving scale.

## 12. Recompute-cheaper-than-KV variants: HCache, HybridServe, Apt-Serve

These three matter because they change MOSAIC's recompute action: instead of
recomputing from *tokens* (full prefill), store a smaller surrogate — hidden states
or activations — from which KV is rebuilt by projection only.

### 12a. HCache

- "Fast State Restoration in LLM Serving with HCache" — Shiwei Gao, Youmin Chen,
  Jiwu Shu. https://arxiv.org/abs/2410.05004 (arXiv Oct 2024). **PARTIAL**
  (abs-level verification; venue **UNVERIFIED**).
- Stores intermediate activations (one hidden vector per layer/token) instead of
  K+V; on eviction, restores KV by applying W_K/W_V projections, cheaper than
  token-level recompute (skips FFN chain) and less I/O than host offloading.
  Storage is ~half of KV (one tensor vs two).

### 12b. HybridServe / CAPTURE (KV–activation hybrid caching)

- "Throughput-Oriented LLM Inference via KV-Activation Hybrid Caching with a
  Single GPU" (arXiv v2 title; v1: "Efficient LLM Inference with Activation
  Checkpointing and Hybrid Caching") — Sanghyeon Lee, Hongbeen Kim, Soojin Hwang,
  Guseul Heo, Minwoo Noh, Jaehyuk Huh. https://arxiv.org/abs/2501.01792 ;
  ICCD 2025, doi:10.1109/ICCD65941.2025.00045 (per arXiv journal reference).
  **PARTIAL** (title changed across versions; v2 abstract reportedly renames the
  system CAPTURE — **UNVERIFIED** which name is canonical).
- PagedAttention-based block management where each block is either a KV block or
  an *activation-cache (ACT) block* (half the bytes); the KV:ACT ratio is chosen
  to balance PCIe weight/KV transfer against GPU recomputation overlap (mini-batch
  formation). Authors report 2.19× throughput over FlexGen-class offloading.
- GPU/single-GPU offline-throughput framing; ratio from a policy/model, not live
  CPU-cost measurement.

### 12c. Apt-Serve

- "Apt-Serve: Adaptive Request Scheduling on Hybrid Cache for Scalable LLM
  Inference Serving" — Shihong Gao, Xin Zhang, Yanyan Shen, Lei Chen.
  https://arxiv.org/abs/2504.07494 ; *Proc. ACM Manag. Data* 3(3) (SIGMOD 2025),
  doi:10.1145/3725394. **VERIFIED** (arXiv + ACM listing).
- Hybrid KV + hidden cache (hidden = half bytes, recompute-on-read), with an
  *adaptive runtime scheduler* that, per iteration, monitors pending time and
  memory demand and re-optimizes batch composition + cache-type assignment under a
  memory constraint. Authors report up to 8.8× effective throughput (SLO-attaining)
  vs prior serving systems on 13B–66B models.
- GPU serving; adaptivity is over batch composition/SLOs, not over local device costs.

**MOSAIC implication of §12:** MOSAIC's "valid prefix recomputation" must be
specified against these: token-level recompute (simplest, works with llama.cpp
today, costs a full incremental prefill) vs activation/hidden-level recompute
(half the storage of KV, projection-only rebuild, but requires engine surgery to
capture per-layer hidden states and more RAM than tokens). If MOSAIC claims
recompute as an action, reviewers will ask why not HCache-style. A CPU-only answer
(not "GPU overlap") is required: on one CPU, token recompute serializes against
decode; hidden-state rebuild is cheaper per token but its storage competes with
the RAM MOSAIC is trying to save. That trade-off is measurable and is a legitimate
MOSAIC experiment.

## 13. Memory-aware scheduling: Orca, FastServe, Mooncake

### 13a. Orca

- "Orca: A Distributed Serving System for Transformer-Based Generative Models" —
  Gyeong-In Yu, Joo Seong Jeong, Geon-Woo Kim, Soo-jeong Kim, Byung-Gon Chun.
  OSDI 2022. **PARTIAL** (bibliography corroborated; no arXiv abs fetched here —
  USENIX proceedings: https://www.usenix.org/conference/osdi22/presentation/yu).
- Iteration-level (continuous) batching: schedule one forward iteration at a time,
  admit/evict requests between iterations; reserves worst-case KV slots at admission
  to guarantee completion (no preemption). GPU cluster serving.
- **MOSAIC relevance:** Orca's reservation policy is what PagedAttention later
  relaxed; neither addresses *what to do* when a single sequence's KV exceeds RAM
  on one slow CPU — MOSAIC's regime is outside Orca's problem statement (batch
  utilization on many GPUs).

### 13b. FastServe

- "FastServe: Iteration-Level Preemptive Scheduling for Large Language Model
  Inference" (NSDI '26 version) / arXiv v1 "Fast Distributed Inference Serving for
  Large Language Models" — Bingyang Wu, Yinmin Zhong, Zili Zhang, Shengyu Liu,
  Fangyue Liu, Yuanhang Sun, Gang Huang, Xuanzhe Liu, Xin Jin.
  https://arxiv.org/abs/2305.05920 ; NSDI '26 prepub PDF via USENIX.
  **PARTIAL** (arXiv abs fetched; NSDI'26 final text **UNVERIFIED** — cite the
  arXiv version for specifics).
- Skip-join MLFQ preemptive scheduling (preempt at token granularity; join the
  lowest queue whose quantum fits the prefill/init phase) + *proactive* KV swap
  GPU↔host using estimated-next-scheduling-time, overlapped with compute.
  Authors report up to 31.4×/17.9× throughput at equal average/tail latency vs vLLM
  (abstract, arXiv version).
- **MOSAIC relevance:** FastServe explicitly compares proactive swap vs reactive
  swap vs recompute under memory pressure and finds proactive swap wins *on GPUs*
  (because swap cost can be hidden under other jobs' compute). On a single-stream
  CPU there is no other job to hide behind — spill/reload is on the critical path.
  FastServe is thus evidence *against* naively porting GPU swap policy to MOSAIC,
  and for MOSAIC's measured-cost premise.

### 13c. Mooncake

- "Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving" —
  Ruoyu Qin, Zheming Li, Weiran He, Mingxing Zhang, Yongwei Wu, Weimin Zheng,
  Xinran Xu. https://arxiv.org/abs/2407.00079
- **Date/Venue:** arXiv Jun 2024 (versions to 2025/26); FAST 2025 is reported by
  secondary sources (**PARTIAL/UNVERIFIED** in this review — check USENIX FAST'25
  proceedings before citing venue/Best-Paper claims).
- Separates prefill/decode clusters; underutilized cluster CPU/DRAM/SSD (+NIC)
  forms a disaggregated KVCache pool (content(addressed)-by-prefix-hash blocks);
  KVCache-centric scheduling balances load vs TTFT/TBT SLOs, with prediction-based
  early rejection under overload; layer-wise prefill streams KV to decode nodes.
  Authors report up to 525% throughput gain in simulation at SLO and +75% handled
  requests on real Kimi workloads (abstract; note version-dependent numbers —
  earlier arXiv versions differ, per secondary comparison).
- **MOSAIC relevance:** Owns "KV as a first-class pooled resource across tiers" at
  cluster scale. MOSAIC's single-machine tiering is a miniature of the same idea;
  cite Mooncake/LMCache as the serving-scale prior art and scope MOSAIC to the
  regime they ignore (one user, no cluster, no SLO scheduler, RAM = 16 GB total
  including OS+weights).

## 14. Cross-cutting synthesis: what each mechanism actually decides

| Decision | Best prior art | Decided when | Cost signal |
|---|---|---|---|
| Quantize KV (fixed scheme) | KIVI, KVQuant, GEAR, QAQ, TurboQuant | Offline / at config time | Quality benchmarks, sensitivity analysis |
| Evict tokens (irreversible) | H2O, SnapKV | During decode (H2O) / once at prompt end (SnapKV) | Attention-score importance |
| Joint evict+quantize bits | RDKV | Once, after prefill | Rate–distortion weights from attention |
| Compress+evict placement across tiers | EVICPRESS | Periodically (profiling loop) | Utility = quality + loading delay |
| Load cached prefix vs recompute it | MTDS | At request admission (prefill) | Historical load vs recompute latency |
| Recompute vs swap (preemption) | Stream2LLM; vLLM (later heuristic) | On allocation failure | Offline-profiled latency functions |
| Partial recompute overlapped w/ transfer | KVPR, HybridServe | At scheduling (LP/policy, profiled at start) | Profiled PCIe BW + GPU speed (LP) |
| SSD swap of KV blocks | HiFC, FlexGen, FastServe (host swap) | On memory pressure (scheduler victim) | Assumed bandwidths; endurance-aware layout |
| Paged allocation/sharing | PagedAttention | Continuously (allocation) | — (utilization mechanism, no policy) |

Reading of the table: every row decides *something* MOSAIC wants to decide, but no
row decides **all of retain / quantize / SSD-spill / recompute / evict, per block,
during decode, from costs measured live on the execution device**. That sentence is
the entire novelty surface — and it is narrow (§16–17).

## 15. On the "valid prefix" constraint for recomputation (a correctness note)

Recomputation is only valid for a *prefix*: KV for token *i* depends on all tokens
`< i` through every layer, so dropping middle segments and later "recomputing just
them" from tokens is **not** equivalent to incremental prefill — the recomputed
segment must be re-run with its full prefix context (attention over retained prefix
KV), and any *modified* token invalidates all subsequent KV. Three consequences
MOSAIC must respect (and prior art respects implicitly):

1. Token-level recompute recovery = re-prefill from the divergence point with the
   retained prefix KV resident. Cost grows with (prefix length × recomputed length),
   including attention reads over the prefix — not linear in segment length alone.
2. Activation/hidden-state rebuild (§12) avoids re-running FFN/attention for the
   prefix *only because* the surrogate was captured during the original forward
   pass; it is not available for KV produced by a stock llama.cpp run unless the
   engine is modified to capture it.
3. Eviction (SnapKV/H2O) is *not* recompute-compatible recovery: evicted middle KV
   cannot be restored by recomputing that segment alone; restoring it means
   re-prefilling from the eviction point. Policies that mix eviction with later
   exact restoration are incorrect unless they re-prefill the suffix — at which
   point the "eviction" was really a recompute policy with extra steps.

Any MOSAIC design that treats blocks as independently recomputable units is wrong;
block independence holds for *storage/transfer/quantization*, not for token-level
recomputation. The cost model in §16 is written accordingly.

---

## 16. Precise possible research gap for an online measured CPU-native controller

A defensible gap statement (each clause is needed; dropping any one clause lands in
published prior art):

> No verified prior work implements a controller that, **during single-stream
> decode on a GPU-less CPU-only machine with a hard total-RAM budget shared with
> weights and the OS**, decides **per KV block** (or per layer-segment) among
> *retain in RAM (FP16) / retain quantized (asymmetric K/V) / spill to local NVMe /
> drop-and-recompute-from-valid-prefix / evict*, using **costs re-measured online
> on that machine** — CPU recompute throughput at current context length, AVX2
> dequantize+attention overhead per step, SSD read latency at the chosen block
> size (page-cache-warm vs cold), and live memory pressure — with hysteresis/safety
> margins so the controller does not oscillate or thrash the SSD.

Why each qualifier is load-bearing:

- **Single-stream CPU-only:** KVPR/FastServe/Stream2LLM/HybridServe hide transfer
  or swap under *other* GPU work; on one CPU core-set, recompute, dequantize, and
  SSD reads all serialize against decode. Their cost rankings (often
  recompute-cheap-on-GPU) can invert.
- **Hard total-RAM budget incl. weights+OS:** serving papers budget GPU HBM for KV
  with abundant host RAM behind it; MOSAIC's 16 GB must hold weights + KV + macOS.
  The binding constraint is often OS swap of weight pages (mmap), a cost no
  GPU-serving model includes.
- **Per block, during decode:** MTDS decides at prefill admission; RDKV once after
  prefill; EVICPRESS periodically over *contexts*. None re-decides placement of an
  already-generated, still-growing cache mid-decode as pressure changes.
- **Four-plus actions jointly:** MTDS has load/recompute but no quantize;
  EVICPRESS compress/evict but no first-class token-recompute with prefix validity;
  Stream2LLM recompute/swap but offline-profiled and GPU; KVSwap spill/reload but
  no quantize/recompute choice. The joint action set + live costs is the gap.
- **Online re-measurement:** KVPR profiles at start (authors' stated limitation);
  Stream2LLM profiles offline per platform; MTDS keeps historical latencies but
  classifies requests rather than maintaining a device cost model. Thermal drift,
  background load, SSD page-cache state, and OS pressure make static profiles stale
  on a laptop in ways they are not on a benchmarked server GPU.

A second, supporting gap (empirical, cheaper to claim): there is no verified
published *cost-crossover measurement* on vintage x86 CPU-only hardware for
KV-specific actions — e.g. at what context length SSD reload of a block beats
incremental-prefill recompute on AVX2, and whether q4/q8 dequantize overhead makes
"quantized resident" slower than "FP16 resident" per decode step at short context
(the FlashAttention/GGML kernel reality on CPU, vs GPU papers where narrower KV is
pure win). KVSwap (Jetson GPU) and LLM-in-a-Flash (Apple Silicon GPU/CPU) bracket
this regime without measuring it.

## 17. Honest novelty assessment

**Is the MOSAIC combination novel? No — not as a combination of mechanisms.**
Retain/compress/offload/recompute/evict adaptivity, measured-cost choice between
reload and recompute, periodic utility-based re-placement across tiers, joint
evict+quantize allocation, SSD KV tiers with block mapping, and paged KV
substrates are all published, several of them in 2025–2026. A proposal claiming
novelty for "an online cost-aware controller choosing among KV retention,
quantization, SSD offloading, and prefix recomputation" in the abstract would be
rejected against KVPR + MTDS + EVICPRESS + Stream2LLM alone.

**What narrower, defensible contribution remains?** Three, in decreasing strength:

1. **Regime transfer with inverted costs (systems/empirical).** Demonstrate that
   GPU-derived orderings fail CPU-only, and quantify the new crossover surface on
   the target class of hardware: recompute (incremental prefill on AVX2) vs NVMe
   reload (macOS page cache, mmap vs pread, warm vs cold) vs quantized-resident
   (per-step dequant tax, amortized over remaining decode length). The
   amortization framing — *spill/reload and recompute are one-shot costs;
   quantization is a per-step tax; retention is a per-byte RAM rent* — judged over
   expected remaining decode tokens per block, is a clean, testable model that the
   serving literature (batch/SLO objectives, short expected lifetimes) does not need
   and therefore does not state. This is a real contribution if measured carefully.
2. **A working online controller in a CPU engine (implementation).** Per-block
   placement during decode in a llama.cpp-class engine, with online cost tracking,
   hysteresis, SSD write-endurance guardrails (append-only, wear budget — a 2017
   laptop SSD is not a datacenter pSLC device; cf. HiFC), and a hard quality gate
   (no eviction action that cannot be recovered exactly, unless explicitly budgeted).
   Novelty = instantiation + CPU-only semantics, not algorithm form. Must be
   benchmarked against best fixed policies *and* faithful adaptations of
   MTDS-rule / EVICPRESS-utility / Stream2LLM-cost-model baselines ported to the
   same engine, or the comparison is against strawmen.
3. **Negative/conditional knowledge (also publishable).** Conditions under which the
   controller should *not* switch (short remaining decode, warm page cache,
   thermal headroom, small context where RAM pressure never binds) — i.e. a map of
   where fixed FP16/q8_0 resident KV is already optimal. Given Stream2LLM's own
   finding that cost-based eviction sometimes loses to pure recompute, an honest
   MOSAIC result may be "adaptivity wins only in regime X" — that is still a
   contribution, and a more credible one than an unconditional speedup claim.

**Claims MOSAIC must not make:** first adaptive KV controller; first measured-cost
recompute-vs-reload choice; first joint compress+evict; first SSD KV tier; first
asymmetric K/V quantization; CPU-resident quantization speedup without per-step
dequant accounting; any speedup vs GPU serving systems. Each is refuted by a
section above.

## 18. Bibliography (verification URLs)

1. Alizadeh et al., LLM in a Flash, ACL 2024. https://arxiv.org/abs/2312.11514 · https://aclanthology.org/2024.acl-long.678/
2. Jiang et al., KVPR, ACL Findings 2025. https://arxiv.org/abs/2411.17089 · https://aclanthology.org/2025.findings-acl.997/
3. Liu et al., CacheGen, SIGCOMM 2024. https://arxiv.org/abs/2310.07240
4. Sun et al., ShadowKV, ICML 2025. https://arxiv.org/abs/2410.21465 · https://proceedings.mlr.press/v267/sun25b.html
5. Jeong et al., HiFC, NeurIPS 2025. https://papers.nips.cc/paper_files/paper/2025/hash/4431224d3762aa655f0aee4eaf04ff16-Abstract-Conference.html
6. Kwon et al., PagedAttention/vLLM, SOSP 2023. https://arxiv.org/abs/2309.06180
7. Liu et al., KIVI, ICML 2024. https://arxiv.org/abs/2402.02750
8. Hooper et al., KVQuant, NeurIPS 2024 (venue PARTIAL). https://arxiv.org/abs/2401.18079
9. Kang et al., GEAR. https://arxiv.org/abs/2403.05527 · https://proceedings.mlr.press/v262/kang24a.html
10. Cheng et al., QAQ, ICCV-W 2025. https://arxiv.org/abs/2403.04643
11. Li et al., SnapKV, NeurIPS 2024. https://arxiv.org/abs/2404.14469
12. Zhang et al., H2O, NeurIPS 2023. https://arxiv.org/abs/2306.14048
13. Zhang et al., RDKV, arXiv 2026. https://arxiv.org/abs/2605.08317
14. Zandieh et al., TurboQuant, arXiv 2025 (venue UNVERIFIED). https://arxiv.org/abs/2504.19874
15. ggml-org/llama.cpp (repo/docs; no paper). https://github.com/ggml-org/llama.cpp
16. Sheng et al., FlexGen, ICML 2023 (PARTIAL venue). https://arxiv.org/abs/2303.06865
17. Wang et al., MTDS, Complex & Intelligent Systems 2026. https://link.springer.com/article/10.1007/s40747-025-02200-4
18. Feng et al., EVICPRESS, arXiv 2025. https://arxiv.org/abs/2512.14946
19. Bachkaniwala et al., Stream2LLM, MLSys 2026. https://arxiv.org/abs/2604.16395
20. Zhang et al., KVSwap, arXiv 2025. https://arxiv.org/abs/2511.11907
21. Liu et al., LMCache, arXiv 2025. https://arxiv.org/abs/2510.09665
22. Gao et al., HCache, arXiv 2024 (PARTIAL). https://arxiv.org/abs/2410.05004
23. Lee et al., HybridServe/CAPTURE, ICCD 2025 (PARTIAL title). https://arxiv.org/abs/2501.01792
24. Gao et al., Apt-Serve, SIGMOD/PACMMOD 2025. https://arxiv.org/abs/2504.07494
25. Yu et al., Orca, OSDI 2022 (PARTIAL). https://www.usenix.org/conference/osdi22/presentation/yu
26. Wu et al., FastServe, arXiv 2023 / NSDI'26 (PARTIAL final venue). https://arxiv.org/abs/2305.05920
27. Qin et al., Mooncake, arXiv 2024 / FAST 2025 (PARTIAL venue). https://arxiv.org/abs/2407.00079
