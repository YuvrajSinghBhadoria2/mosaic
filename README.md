# MOSAIC — Memory-Orchestrated System for Adaptive Inference on CPUs

CPU-native LLM inference research: an online, cost-aware controller that
dynamically chooses per KV-cache block among RAM retention, compression,
NVMe SSD offload, and valid prefix recomputation under changing accounted
RAM-budget pressure and workloads (OS pressure is sampled and logged as
`os_pressure_ratio`, but demotion is driven by the exact accounted budget). Target machine: 2017 Intel i7 MacBook (6C/12T,
16 GB, AVX2, macOS) — no GPU.

**Status: research prototype, iteratively verified.** See
`docs/PROJECT_STATUS.md` for phase/completion status, `docs/BENCHMARK_RESULTS.md`
for measured results (raw data in `benchmarks/results/`), and
`research/NOVELTY_HYPOTHESIS.md` for the honest novelty assessment
(the broad retain/compress/offload/recompute combination is prior art;
MOSAIC's falsifiable claim is narrower — see EXPERIMENT_DESIGN C1–C10).

## Architecture
C++17 core (`include/mosaic`, `src/`): block manager with RAM /
compressed-RAM / SSD (POSIX + crc32) / dropped-recomputable tiers, codecs
(Raw, Zlib lossless, FP16, INT8 lossy), EMA-calibrated cost model,
adaptive controller with hysteresis, memory-pressure + hardware probes.
Backend: vendored Torchless AVX2 engine (`vendor/torchless/`, additive
KV-accessor patch only). Python driver orchestrates decode, sequence
switching, and benchmarks (`python/mosaic_driver.py`).

## Build & test
```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib
cp build/libmosaic.dylib ./libmosaic.dylib
./build/mosaic_tests        # C++ unit tests
./build/hw_probe            # runtime hardware detection (never assumes AVX2)
python3 benchmarks/baseline_check.py --n 16
```

## Key measured facts so far (details in docs/BENCHMARK_RESULTS.md)
- Torchless smoke PASS; oracle↔native argmax 12/12 on SmolLM2-135M.
- All placement policies token-exact on switch round-trip at pilot scale.
- Prefix recompute restore ≫ SSD restore at measured scales (crossover
  study in `benchmarks/exp_crossover.py`); zlib barely compresses FP32 KV.

Docs: `docs/` (BUILD, USAGE, TESTING, BENCHMARKING, ARCHITECTURE,
HARDWARE, REPO_AUDIT). Research: `research/` (literature review,
related-work matrix, novelty hypothesis, experiment design, paper draft).

## Ultimate-completion additions (research/ultimate-completion branch)
Experiment orchestrator (`benchmarks/orchestrator.py`), backend adapter
(`python/backend_adapter.py`), Research Explorer (`research/explorer/`),
fig10–fig12, consolidated paper candidate (`research/PAPER_FINAL.md`),
final deliverables (`research/FINAL_*.md`). Validate anytime:
`python3 benchmarks/orchestrator.py validate`.
