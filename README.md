# MOSAIC — Memory-Orchestrated System for Adaptive Inference on CPUs

CPU-native LLM inference research: an online, cost-aware controller that
dynamically chooses per KV-cache block among RAM retention, compression,
NVMe SSD offload, and valid prefix recomputation under changing accounted
RAM-budget pressure and workloads (OS pressure is sampled and logged as
`os_pressure_ratio`, but demotion is driven by the exact accounted budget).
Target machine: 2017 Intel i7 MacBook (6C/12T, 16 GB, AVX2, macOS) — no GPU.
Also validated on Linux x86_64 (container/CI) for the C++ core and Torchless
stack; ARM64 remains unvalidated (AVX2-only kernel).

**Status: research prototype, iteratively verified; NOT publication-ready.**
See `docs/PROJECT_STATUS.md` for phase/completion status,
`docs/BENCHMARK_RESULTS.md` for measured results (raw data in
`benchmarks/results/`, preserved unmodified since freeze — additions only),
and `research/NOVELTY_HYPOTHESIS.md` for the honest novelty assessment
(the broad retain/compress/offload/recompute combination is prior art;
MOSAIC's falsifiable claim is narrower — see EXPERIMENT_DESIGN C1–C10).
Frozen baseline: tag `mosaic-v1.0` (`144094b`), never moved.

## Architecture
C++17 core (`include/mosaic`, `src/`): block manager with RAM /
compressed-RAM / SSD (POSIX file-per-block, header+payload CRC32, fsync,
header-field validation and `recover_ssd()` restart adoption) /
dropped-recomputable tiers; codecs (Raw, Zlib lossless, FP16, INT8 lossy
with validated per-row scales); EMA-calibrated cost model with per-call
overhead terms and a quadratic recompute term (calibrated from measured
deltas, including compress/decompress rates); adaptive controller
(single-pass min predicted restore-cost/byte, hysteresis, min-residency);
memory-pressure + hardware probes. C ABI is exception-safe (try/catch at
every entry), geometry-validated at create, and offers a capacity-checked
`mosaic_get_block_cap`. SIMD requirements (AVX2+F16C+FMA) are gated before
the Torchless kernel loads — direct `q8lib` users included.
Backends: vendored Torchless AVX2 engine (`vendor/torchless/`, additive
KV-accessor patch only) and a real patched llama.cpp integration
(`python/llamacpp_backend.py`). Python driver orchestrates decode, sequence
switching, and benchmarks (`python/mosaic_driver.py`).

## Build & test
```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib   # macOS; Linux: clang-built libq8.so
cp build/libmosaic.dylib ./libmosaic.dylib                  # Linux: libmosaic.so
./build/mosaic_tests        # 212 C++ checks (Release); ASan/UBSan/TSan builds also pass
./build/hw_probe            # runtime hardware detection (never assumes AVX2)
./build/fuzz_smoke 1 50000  # deterministic codec/SSD fuzz smoke (no-crash)
python3 benchmarks/baseline_check.py --n 16
python3 benchmarks/orchestrator.py validate
```
Python regression tests live in `tests/test_*.py` (geometry, SIMD gates,
restore logits, demoted-cache refresh, tiered invariants, orchestrator
timeout, hardcoded-path guard). Linux: the same build passes in CI
(`ubuntu-latest`, core tests) and in a local Linux container including the
Torchless kernel and a real GGUF model.

## Key measured facts (details in docs/BENCHMARK_RESULTS.md)
- Baseline (fresh repro): NumPy-oracle ↔ native argmax **16/16**, first-step
  logit max-diff 0.474 (SmolLM2-135M); all placement policies token-exact on
  switch round-trip.
- Workload shift (preregistered): adaptive beats best **lossless** static
  (0.80× historical v2, bootstrap CI [0.646, 0.952]; fresh scaled run
  0.30× vs static-SSD) but not best **lossy** static INT8 (≈1.8×) — quality
  class matters; universal superiority is not claimed.
- Recompute never wins at ≤2048 tokens: prefix replay is **54–190×** SSD
  restore cost (fresh reproduction 56–118×, same verdict). Zlib barely
  compresses FP32 KV.
- llama.cpp managed demo (fresh): SSD/adaptive/INT8 arms all **24/24**
  token-match vs unmanaged; adaptive controller demoted **623 blocks**.
- Preregistered failures preserved as findings: **C7 FAIL** (INT8 not
  transparent: 94.5% argmax agreement) and **C8 FAIL** historically
  (held-out cost prediction); a fresh Exp-J-v4 grid passes thresholds this
  run with per-block overhead forms — see `research/MOSAIC_FINAL_*.md`.

## Repository layout
- `src/`, `include/mosaic/` — C++ core and C ABI
- `python/` — Torchless + llama.cpp drivers/backends
- `benchmarks/` — experiment scripts, orchestrator, raw results corpus
- `tests/` — C++ unit tests + Python regression tests + fuzz harness
- `docs/` — build/usage/testing/architecture/status/results documentation
- `research/` — experiment design, literature, paper drafts, final audits
- `vendor/torchless/` — vendored Torchless engine (additive patch only)

Validate anytime: `python3 benchmarks/orchestrator.py validate`
(frozen-tag integrity + add-only results).
