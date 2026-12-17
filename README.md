# MOSAIC

### Memory-Orchestrated System for Adaptive Inference on CPUs

**A CPU-native KV-cache memory manager for real `llama.cpp` inference** — it decides, per KV block and online, whether to keep data in RAM, compress it, or offload it to SSD, then restores it byte-exactly so outputs stay token-identical.

> Built for the boring-but-real machine: a 2017 Intel i7 MacBook (6C/12T, 16 GB, AVX2, no GPU). The goal was not to chase GPUs — it was to make small local inference *actually survive memory pressure*.

<p>
  <img alt="C++17" src="https://img.shields.io/badge/core-C%2B%2B17-00599C?logo=c%2B%2B&logoColor=white">
  <img alt="llama.cpp" src="https://img.shields.io/badge/inference-llama.cpp-7B5EA7">
  <img alt="CPU only" src="https://img.shields.io/badge/target-CPU--only_AVX2-2E7D32">
  <img alt="tests" src="https://img.shields.io/badge/tests-213%2F213_pass-brightgreen">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-black">
</p>

---

## Why we built this

Running LLMs on CPU is possible. Running them **reliably when RAM runs out** is where it gets ugly.

The usual options are bad in different ways:

| Option | What happens in practice |
|---|---|
| Keep everything in RAM | Fast until it isn't — then the OS starts swapping and latency falls off a cliff. |
| Offload everything to SSD | Safe, but you pay SSD latency even when RAM was available. |
| Compress everything | Saves memory, but compression isn't free and can be pointless on incompressible data. |
| Quantize KV blindly | Smaller, but it can silently change outputs. |

**Our thought:** the KV cache is not one blob. It is a set of blocks with different restore costs. A system should *measure* the cost of keeping/compressing/offloading each block and choose the cheapest safe move **at runtime** — while guaranteeing the generated tokens do not change.

That became MOSAIC.

---

## What MOSAIC does

```mermaid
flowchart LR
    P[Prompt / active decode] --> L[llama.cpp + patched KV access]
    L --> BM[MOSAIC Block Manager]

    BM --> R[RAM\nhot blocks]
    BM --> Z[Compressed RAM\nzlib, lossless]
    BM --> S[SSD\nfile-per-block + CRC32 + fsync]

    R --> C{Adaptive controller\nEMA cost model}
    Z --> C
    S --> C

    C -->|budget pressure| D[Demote cheapest blocks/byte]
    C -->|block needed| X[Restore exact bytes]
    X --> L
    L --> O[Token output\nmust match exactly]
```

**Core idea:** every demotion/restore is a measured tradeoff, not a static policy.

- **Lossless by default.** Raw / zlib / SSD tiers preserve bytes exactly.
- **Token-exact gate.** A run is only “good” if outputs match the reference.
- **Online controller.** EMA-calibrated cost model (SSD read/write, compress/decompress, recompute term) picks the cheapest restore path per byte.
- **Real serving.** Custom HTTP front-end over patched `libllama` (not a simulator).

---

## Architecture (the actual system)

```mermaid
flowchart TB
    subgraph Serving[Python serving layer]
        API[HTTP server\npython/mosaic_server.py]
        SCHED[Session scheduler\nFIFO admission + fair-share caps]
        STICKY[Sticky sessions\nblock-aligned KV reuse]
        PSI[PSI telemetry / predictor hooks]
    end

    subgraph Core[C++17 core]
        BM[BlockManager\nRAM / Compressed / SSD / Dropped]
        COST[EMA cost model\ncalibrated from measured deltas]
        CTRL[Adaptive controller\nmin restore-cost/byte + hysteresis]
        CODEC[Codecs\nRaw, Zlib, FP16, INT8]
        STORE[SSD store\nheader+payload CRC32, fsync, recover]
    end

    subgraph Engine[Inference engine]
        LL[llama.cpp backend\npatched KV accessor]
        TORCH[Torchless AVX2 path\nkernel-gated]
    end

    API --> SCHED --> STICKY --> LL
    LL <--> BM
    BM <--> COST <--> CTRL
    BM <--> CODEC
    BM <--> STORE
    PSI --> CTRL
```

---

## Measured results (honest)

### What is solid

| Result | Evidence | Verdict |
|---|---|---|
| Lossless adaptive placement beats best static lossless policy under shift | v1 preregistered: 0.80× makespan vs SSD, bootstrap CI [0.646, 0.952]; fresh scaled 0.30× vs static-SSD | ✅ measured |
| Token-exact correctness | 32/32 scheduler proof exact; 160-request soak 0 errors/mismatches; 2016/2016 C2 confirmatory requests exact; 213/213 C++ tests pass | ✅ preserved |
| Real llama.cpp integration | Option-B server over patched libllama; 24/24 token-match vs unmanaged (v1 demo) | ✅ real |
| 32-session scheduler + soak | 32/32 exact (24.7s vs 94.5s baseline context); 160-request soak, RSS growth 18.3MB, pins cleared | ✅ measured |
| Linux PSI signal readable by system | `/proc/pressure/*` read in Colima Linux guest; server reads PSI (available=true) | ✅ partial |

### What we tried and it did NOT win (kept on purpose)

| Experiment | Result | Verdict |
|---|---|---|
| **Predictive controller beats reactive** (MOSAIC2 C2, preregistered, frozen) | 9 blocks, 2016/2016 exact. Median p95I ratio 0.916 (need ≤0.90), 95% CI [0.691,1.160]; SSD overhead 1.481× (>1.25) | ❌ **FAIL** (honest negative) |
| **INT8/FP16 “transparent” lossy KV** | INT8 242–244/256 argmax agreement; FP16 whole 249/256, safe-8 248/256 (gate 251/256) | ❌ FAIL (quality not transparent) |
| **Recompute instead of SSD restore** (≤2048 tokens) | 54–190× SSD restore cost | ❌ never wins (negative result) |
| **SLO protection benefit** (C4) | 0 SLO violations in both arms; no ≥10% interactive p95 improvement | ⚠️ partial / no demonstrated benefit |
| **End-to-end PSI-driven budget transition** (C3) | PSI readable + wired; sustained pressure window didn’t produce convincing avg10/avg60 transition in constrained VM | ⚠️ partial |

We keep failures because fake “all green” research is useless. The negative results shaped the design (lossless default, recompute rejected, predictor not claimed as a win).

---

## The story: what broke, what we learned

### 1. “Just compress the KV cache”
**Issue:** zlib barely compresses FP32 KV, and compression CPU cost matters.  
**Fix:** made compression a *measured option* in a cost model, not a default. The controller compares predicted restore cost/byte before demoting.

### 2. “Lossy INT8 will be basically free”
**Issue:** it wasn’t. Argmax agreement fell below the gate (C7 FAIL). Even “safe” FP16 variants missed the threshold.  
**Fix:** refused to silently ship lossy behavior. Default remains lossless; lossy results are documented as negative evidence.

### 3. “Recompute is cheaper than SSD”
**Issue:** at ≤2048 tokens, prefix replay was **54–190×** the SSD restore cost.  
**Fix:** dropped recompute as a winning tier for this regime. Negative result, big design simplification.

### 4. “A smarter predictor will obviously beat reactive”
**Issue:** it didn’t. We froze a protocol, ran 4 pre-freeze pilots, then a 9-block preregistered confirmatory. All 2016/2016 requests were token-exact — but predictive did **not** beat reactive on the primary metric (median 0.916, CI crossing 1.0) and spent 1.48× more SSD traffic.  
**Fix:** reported it as **FAIL**. No threshold moved. No “we tuned until it passed”.

### 5. “Linux PSI integration should be easy to prove”
**Issue:** reading PSI was easy; producing a convincing sustained PSI-stall transition in a constrained 16 GB Colima VM was not. The coupling uses a 60s window (`avg60`), so short pressure pulses didn’t move it enough.  
**Fix:** documented the concrete diagnosis and kept C3 partial instead of faking a demo.

### 6. The real constraint: 16 GB laptop
**Issue:** 32 sessions × 32K context is fantasy on 16 GB.  
**Fix:** explicit ladder — many short sessions + single-session long-context proof. Hardware limits are written down, not hidden.

---

## Quick start

```bash
# 1) Build core (C++17 + zlib)
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4

# 2) Run tests (213 C++ checks)
./build/mosaic_tests
./build/fuzz_smoke 1 50000

# 3) (macOS) place kernel/lib artifacts for Torchless path
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib
cp build/libmosaic.dylib ./libmosaic.dylib

# 4) Run the real server (needs patched llama.cpp + a GGUF model)
MOSAIC_LLAMA_LIB=/path/to/libllama.dylib \
python3 python/mosaic_server.py \
  --model /path/to/smollm2-135m-q8_0.gguf \
  --port 18080 --pool 2 --threads 1 --max-sessions 2
```

Linux: same CMake build passes for core/tests; Linux server evidence requires a linux-built `libllama.so` and the model available in the guest.

---

## Reproduce key evidence

| What | Command | Artifact |
|---|---|---|
| C++ correctness | `./build/mosaic_tests` | 213 passed, 0 failed |
| Fuzz smoke | `./build/fuzz_smoke 1 50000` | no crash |
| 32-session scheduler proof | `python3 benchmarks/test_scheduler32.py` | `benchmarks/results/scheduler32_*.json` |
| 160-request soak | `python3 benchmarks/test_soak.py` | `benchmarks/results/soak_*.json` |
| C2 confirmatory verdict | see `research/MOSAIC2_EXPERIMENT_PLAN.md` | `benchmarks/results/mosaic2_c2_confirmatory_verdict_20261217.json` |
| C4 SLO contention eval | `python3 benchmarks/c4_slo_eval.py` | `benchmarks/results/mosaic2_c4_slo_eval_20261217.json` |

Details: [`research/MOSAIC2_REPRODUCIBILITY.md`](research/MOSAIC2_REPRODUCIBILITY.md) · Results: [`research/MOSAIC2_FINAL_RESULTS.md`](research/MOSAIC2_FINAL_RESULTS.md)

---

## Repository layout

```text
include/mosaic/   C++ public headers (block manager, cost model, codecs, C ABI)
src/              C++ core implementation
python/           llama.cpp backend + HTTP server + dashboard
benchmarks/       experiment scripts, manifests, raw results (add-only)
tests/            C++ unit tests + Python regression tests
vendor/torchless/ vendored AVX2 Torchless kernel (patched KV access only)
research/         protocols, gap audit, results, paper rebuild
docs/             status, benchmark notes, architecture
```

---

## Project status (honest)

- **Core MOSAIC contribution:** research-release candidate — adaptive lossless KV placement for real llama.cpp CPU inference, token-exact, measured.
- **MOSAIC 2.0 (all 8 frozen criteria): NOT complete.** C2 FAIL (preregistered). C3/C4/C1/C6/C7/C8 partial. C5 PASS so far.
- **Frozen v1 baseline:** tag `mosaic-v1.0` (`144094b`) — never moved.
- **Historical failures preserved:** INT8/FP16 quality fails, predictor negative, C2 confirmatory FAIL.

This repo prefers a defensible negative result over a fake green dashboard.

---

## What’s next (if continued)

1. C3: sustained Linux PSI-stall pressure demo with recorded budget/placement transition.
2. C4: contention workload with real SLO violations + demonstrated protection.
3. C6/C8: ASan/UBSan/TSan + clean-checkout end-to-end reproduction package.
4. Predictor redesign (if any) belongs to **MOSAIC 3.0**, not 2.0.

---

## Citation / paper

- Preprint (local): [`research/paper_rebuild/MOSAIC_preprint.pdf`](research/paper_rebuild/MOSAIC_preprint.pdf)
- Source: [`research/paper_rebuild/main_neurips.tex`](research/paper_rebuild/main_neurips.tex)

## License

MIT (see `LICENSE`).
