# MOSAIC — Known Issues & Limitations (as known at audit time)

1. Platform: macOS only for v1 measurements. No Linux perf counters
   (cycles/cache-misses unavailable unless someone verifies a macOS path —
   MOSAIC will report these metrics as NOT AVAILABLE rather than fabricate).
2. Torchless upstream `check_greedy.py` requires `/tmp/ref` (not present).
   MOSAIC correctness oracles: (a) NumPy `model.py` vs native `Fwd` argmax,
   (b) RAM-only decode vs tier-managed decode (must be token-exact for
   lossless tiers; lossy tiers report divergence honestly).
3. Torchless C kernel requires AVX2+F16C+FMA (compile flags). Hardware probe
   must gate this path; machines without it use the NumPy oracle (labelled).
4. macOS memory compressor + APFS page cache confound "RAM pressure" and SSD
   cold-read measurements. Mitigations: MOSAIC-enforced byte budgets (accounting,
   not OS limits), fsync + drop-caches equivalent noted as limited on macOS
   (`purge` requires sudo; may be unavailable in sandbox → mark cold tests
   as warm-cache with explicit labels).
5. Single-sequence-per-context engine: multi-request experiment is implemented
   as interleaved sequence switching (preemption model), documented as such.
6. Python driver overhead pollutes end-to-end timings; controller overhead is
   additionally measured inside C++ and reported separately.
7. SSD tier = one file per block with per-file fsync: place cost dominated by
   fsync syscalls (~500–2000 files/switch). A single backing file / batched
   fsync is future work; C4 (≤2% decision overhead) not met as literally
   defined because place_s bundles SSD write work (decision compute itself
   is negligible after the v2 single-pass fix).
8. Manager `recompute_tokens` stat counts per-block callback REQUESTS
   (475,440/run incl. cache hits), not tokens actually fed to the engine
   (driver ground truth: 1,656/run). Use the driver counter.
9. C7 (INT8 quality) FAIL (remediation Exp F, 2026-12-12): perplexity leg
   passes (ΔPPL +0.171%) but argmax-vs-RAM agreement 242/256 = 94.5% < 98%
   threshold — INT8 transparency refuted; treat INT8 as lossy mode. FP16 also
   fails ≥98% (246/256). Workload generation is repetitive (weak-evidence caveat).
   C8 (held-out prediction MAPE) FAIL (Exp J, frozen params): int8 MAPE 26.6%
   bias +22.7% and ssd bias -18.5% exceed thresholds; mechanism claim weakened,
   not validated. See BENCHMARK_RESULTS.md remediation section.
10. Primary model SmolLM2-135M only; 1.7B spot-check not run. Single machine.
    Workload prompts produce repetitive greedy loops — lossy-tier token
    agreement is weaker evidence than on diverse text.
