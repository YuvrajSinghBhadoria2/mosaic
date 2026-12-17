# MOSAIC

### Memory-Orchestrated System for Adaptive Inference on CPUs

**Real `llama.cpp` inference. Real KV-cache pressure. Real token-exact restore.**  
MOSAIC is a CPU-native memory orchestration system that decides, per KV block and at runtime, whether to keep it in RAM, compress it, or move it to SSD — without changing the generated output.

> Built on the machine everyone said was “too weak for this”: a 2017 Intel i7 MacBook (6C/12T, 16 GB, AVX2, no GPU).

<p>
  <img alt="C++17" src="https://img.shields.io/badge/core-C%2B%2B17-00599C?logo=c%2B%2B&logoColor=white">
  <img alt="llama.cpp" src="https://img.shields.io/badge/engine-patched_llama.cpp-7B5EA7">
  <img alt="CPU only" src="https://img.shields.io/badge/hardware-CPU--only_AVX2-2E7D32">
  <img alt="tests" src="https://img.shields.io/badge/tests-213%2F213_pass-brightgreen">
  <img alt="exactness" src="https://img.shields.io/badge/outputs-token--exact-111111">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-black">
</p>

```mermaid
%%{init: {'theme':'base','themeVariables': {'primaryColor':'#0f172a','primaryTextColor':'#f8fafc','primaryBorderColor':'#38bdf8','lineColor':'#38bdf8','secondaryColor':'#111827','tertiaryColor':'#1e293b'}}}%%
flowchart LR
    A["Prompt / Session"] --> B["MOSAIC HTTP Server\npython/mosaic_server.py"]
    B --> C["Scheduler\nFIFO admission • fair-share caps • sticky sessions"]
    C --> D["Patched llama.cpp backend\nreal decode / KV access"]
    D --> E["MOSAIC Block Manager (C++17)"]
    E --> F["RAM\nhot KV blocks"]
    E --> G["Compressed RAM\nzlib lossless"]
    E --> H["SSD\nfile-per-block + CRC32 + fsync"]
    F --> I["EMA Cost Model\nrestore-cost / byte"]
    G --> I
    H --> I
    I --> J["Adaptive Controller\nbudget pressure -> demote cheapest"]
    J --> E
    E --> K["Exact bytes restored"]
    K --> D
    D --> L["Token-identical output"]
```

---

## The real problem

Local LLM inference doesn’t fail politely. It works… until memory pressure hits.

| Normal approach | What actually happens |
|---|---|
| Keep all KV in RAM | fast, then swap/cliff |
| Push everything to SSD | safe, but slow even when RAM is free |
| Compress blindly | CPU overhead for little gain on FP32 KV |
| Quantize KV blindly | smaller, but output can silently drift |

**The idea behind MOSAIC:** KV cache is not one blob. Every block has a measurable cost.  
So we built a system that **measures, decides, moves, restores, and verifies** — live.

---

## Real request flow (what actually runs)

```mermaid
%%{init: {'theme':'base','themeVariables': {'actorBkg':'#0f172a','actorTextColor':'#f8fafc','actorBorder':'#38bdf8','signalColor':'#e2e8f0','signalTextColor':'#e2e8f0','labelBoxBkgColor':'#111827','labelBoxBorderColor':'#38bdf8','labelTextColor':'#f8fafc','loopTextColor':'#f8fafc','noteBkgColor':'#1e293b','noteTextColor':'#f8fafc'}}}%%
sequenceDiagram
    autonumber
    participant Client as Client/Session
    participant Server as mosaic_server.py
    participant Sched as Scheduler/Admission
    participant Llama as Patched llama.cpp
    participant BM as BlockManager C++
    participant Store as RAM / Zlib / SSD

    Client->>Server: POST /completion (prompt, session, SLO class)
    Server->>Sched: acquire_session() + fair-share budget
    Sched-->>Server: admitted (or queued)
    Server->>Llama: decode(prefill/gen)
    Llama->>BM: block access / pressure signal
    BM->>BM: estimate restore cost per byte (EMA)
    alt over budget
        BM->>Store: demote cheapest blocks (lossless)
        Store-->>BM: bytes written + checksum
    end
    alt needed block not in RAM
        BM->>Store: restore exact bytes
        Store-->>BM: CRC/size validated bytes
        BM-->>Llama: KV block restored
    end
    Llama-->>Server: generated tokens
    Server-->>Client: response (token-exact target)
```

This is the real Option-B path: custom HTTP serving over patched `libllama`, with MOSAIC making placement decisions.

---

## Why we built it

We wanted local inference to behave like a system, not a demo.

The question was simple:

> Can a CPU-only runtime **adapt KV memory in real time** and still give the exact same output?

Not “close enough”. Not “probably same”.  
**Same tokens. Measured.**

---

## What we measured (real, not vibes)

### Solid wins

| What | Real result | Evidence |
|---|---|---|
| Adaptive lossless placement beats static lossless SSD under shift | **0.80×** makespan (CI [0.646, 0.952]) | v1 frozen benchmark |
| 32-session concurrency proof | **32/32 exact**, 24.7s vs 94.5s baseline context | `benchmarks/results/scheduler32_*.json` |
| Soak reliability | **160 requests, 0 errors, 0 mismatches**, RSS growth 10.3MB | `benchmarks/results/soak_test_20261217_194846.json` |
| C2 confirmatory exactness (all requests) | **2016/2016 token-exact** (9 blocks, 2 arms) | `benchmarks/results/mosaic2_c2_confirmatory_verdict_20261217.json` |
| Core tests | **213/213 PASS** (+ ASan/UBSan PASS, fuzz no-crash) | `./build/mosaic_tests`, `scripts/reproduce_core.sh` |
| Real engine integration | patched `llama.cpp` path, token-match vs unmanaged | v1 integration artifacts |

### Honest negatives (kept, not hidden)

| Experiment | Real outcome | Status |
|---|---|---|
| Predictive controller beats reactive (MOSAIC2 C2, preregistered) | median p95I ratio **0.916** (need ≤0.90), CI [0.691,1.160]; SSD overhead **1.481×** | ❌ FAIL |
| Lossy INT8 KV “transparent” | argmax agreement below gate (242–244/256 class) | ❌ FAIL |
| Recompute vs SSD (≤2048 tokens) | **54–190×** worse than SSD restore | ❌ rejected |
| SLO protection benefit (C4) | 0 SLO violations both arms; no ≥10% p95 improvement | ⚠️ partial |
| End-to-end PSI-driven budget transition (C3) | PSI readable/wired; no convincing avg60 transition captured in constrained VM | ⚠️ partial |

```mermaid
%%{init: {'theme':'base','themeVariables': {'primaryColor':'#0f172a','primaryTextColor':'#f8fafc','primaryBorderColor':'#22c55e','lineColor':'#94a3b8','secondaryColor':'#111827','tertiaryColor':'#1e293b'}}}%%
flowchart TB
    subgraph PASS["Measured / PASS"]
        P1["Token-exact outputs\n2016/2016 confirmatory"]
        P2["213/213 tests\nASan+UBSan+fuzz clean"]
        P3["32-session proof\n160-request soak"]
        P4["Lossless adaptive > static SSD\n0.80x under shift"]
    end
    subgraph FAIL["Honest / FAIL-PARTIAL"]
        F1["C2 predictive vs reactive\nFAIL (0.916 median, CI crosses 1.0)"]
        F2["Lossy KV transparency\nFAIL"]
        F3["Recompute path\nrejected (54-190x)"]
        F4["C3 PSI auto-transition\nPARTIAL"]
        F5["C4 SLO benefit\nPARTIAL"]
    end
    PASS --> H["Core MOSAIC = real\nMOSAIC2 full 8-criteria = not complete"]
    FAIL --> H
```

---

## What broke (and how we fixed it)

### 1) “Just compress KV and move on”
- **Issue:** FP32 KV barely compresses; CPU cost is real.
- **Fix:** compression became a measured choice inside an EMA cost model (not a blind default).

### 2) “INT8 KV is basically free”
- **Issue:** output drift. Failed the quality gate.
- **Fix:** hard no. Lossless stays default. Lossy path kept only as negative evidence.

### 3) “Recompute should beat SSD”
- **Issue:** recompute was **54–190×** worse in this regime.
- **Fix:** removed it as a “winning” strategy. The data killed the idea.

### 4) “Predictive will crush reactive”
- **Issue:** we actually tested it. 4 pre-freeze pilots + 9-block preregistered confirmatory.
- **Result:** 2016/2016 exact, but no primary win (0.916, CI crosses 1.0), higher SSD overhead.
- **Fix:** we marked **C2 FAIL**. No threshold moved. No victory lap.

### 5) “PSI proof will be quick”
- **Issue:** signal was easy to read; convincing sustained pressure-driven transition in a constrained VM was not.
- **Fix:** documented the exact cause (`avg60` window + weak/short pressure). Kept C3 partial.

### 6) “16 GB can do everything”
- **Issue:** no, it cannot (32 sessions × 32K is fantasy here).
- **Fix:** explicit ladder: many short sessions + single-session long-context proof.

---

## Build / Run / Reproduce

```bash
# Build + core proof (no model required)
bash scripts/reproduce_core.sh
```

Manual:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4
./build/mosaic_tests
./build/fuzz_smoke 1 50000
```

Run server (needs patched libllama + GGUF):

```bash
MOSAIC_LLAMA_LIB=/path/to/libllama.dylib \
python3 python/mosaic_server.py \
  --model /path/to/smollm2-135m-q8_0.gguf \
  --port 18080 --pool 2 --threads 1 --max-sessions 2
```

| Evidence | Command | Artifact |
|---|---|---|
| Core tests | `bash scripts/reproduce_core.sh` | 213/213 + fuzz no-crash |
| 32-session proof | `python3 benchmarks/test_scheduler32.py` | `benchmarks/results/scheduler32_*.json` |
| Soak | `python3 benchmarks/test_soak.py` | `benchmarks/results/soak_test_*.json` |
| C2 confirmatory | frozen protocol run | `benchmarks/results/mosaic2_c2_confirmatory_verdict_20261217.json` |
| C4 SLO eval | `python3 benchmarks/c4_slo_eval.py` | `benchmarks/results/mosaic2_c4_slo_eval_20261217.json` |

More: [`research/MOSAIC2_REPRODUCIBILITY.md`](research/MOSAIC2_REPRODUCIBILITY.md) · [`research/MOSAIC2_FINAL_RESULTS.md`](research/MOSAIC2_FINAL_RESULTS.md)

---

## Repo map

```text
include/mosaic/   C++ headers (block manager, cost model, codecs, C ABI)
src/              C++ core
python/           patched llama.cpp backend + real HTTP server
benchmarks/       scripts + raw JSON artifacts (add-only)
tests/            C++ tests + python regression tests
scripts/          reproduction scripts
research/         protocols, audits, verdicts, paper
vendor/torchless/ AVX2 Torchless kernel
```

---

## Current status (straight)

- **Core MOSAIC:** research-release candidate (real, measured, token-exact).
- **MOSAIC 2.0 full 8-criteria:** **NOT complete**.
- **C2:** FAIL (preregistered, honest negative).
- **C3/C4:** partial.
- **C5:** pass so far.
- **v1 frozen baseline:** `mosaic-v1.0` (`144094b`).

No fake wins. No hidden failures. Just measured systems work.

## License

MIT — see [`LICENSE`](LICENSE).
