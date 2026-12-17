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

![MOSAIC system architecture](research/figures/architecture/arch_system.svg)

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

## How it works (real architecture)

<table>
<tr>
<td width="50%"><img src="research/figures/architecture/arch_pipeline.svg" alt="MOSAIC pipeline" width="100%"></td>
<td width="50%"><img src="research/figures/architecture/arch_controller.svg" alt="MOSAIC controller" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Pipeline: real serving path over patched llama.cpp</sub></td>
<td align="center"><sub>Controller: EMA cost model + adaptive placement decision</sub></td>
</tr>
</table>

<table>
<tr>
<td width="100%"><img src="research/figures/architecture/arch_lifecycle.svg" alt="MOSAIC block lifecycle" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Block lifecycle: RAM → compressed → SSD → exact restore</sub></td>
</tr>
</table>

### Real request flow (actual runtime path)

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

### Real plots (premium figures)

<table>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig02_h_workload_shift.png" alt="Workload shift" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig03_controller_behaviour.png" alt="Controller behaviour" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Workload shift (real)</sub></td>
<td align="center"><sub>Controller behaviour (real)</sub></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig10_pareto.png" alt="Pareto" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig06_statistical_evidence.png" alt="Statistical evidence" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Pareto frontier</sub></td>
<td align="center"><sub>Statistical evidence</sub></td>
</tr>
</table>

<details>
<summary><b>More real figures (compression, recompute, pressure, concurrency, policies)</b></summary>
<br>
<table>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig04_compression_quality.png" alt="Compression quality" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig05_recompute_vs_ssd.png" alt="Recompute vs SSD" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Compression / quality</sub></td>
<td align="center"><sub>Recompute vs SSD (negative result)</sub></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig07_ssd_patterns.png" alt="SSD patterns" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig08_pressure_lengths.png" alt="Pressure lengths" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>SSD patterns</sub></td>
<td align="center"><sub>Pressure / lengths</sub></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig09_concurrency.png" alt="Concurrency" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig14_reclamation.png" alt="Reclamation" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Concurrency</sub></td>
<td align="center"><sub>Reclamation</sub></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig11_residuals.png" alt="Residuals" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig12_oracle_overhead.png" alt="Oracle overhead" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Residuals</sub></td>
<td align="center"><sub>Oracle overhead</sub></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/final/premium/fig13_cross_model.png" alt="Cross model" width="100%"></td>
<td width="50%"><img src="research/figures/final/premium/fig15_policies.png" alt="Policies" width="100%"></td>
</tr>
<tr>
<td align="center"><sub>Cross model</sub></td>
<td align="center"><sub>Policies</sub></td>
</tr>
</table>
</details>

<details>
<summary><b>Also: exp03 plots + dashboard screenshots</b></summary>
<br>
<table>
<tr>
<td width="50%"><img src="research/figures/exp03/live_pressure_response.png" alt="Live pressure response" width="100%"></td>
<td width="50%"><img src="research/figures/exp03/makespans.png" alt="Makespans" width="100%"></td>
</tr>
<tr>
<td width="50%"><img src="research/figures/exp03/ratios.png" alt="Ratios" width="100%"></td>
<td width="50%"><img src="research/figures/exp03/cross_platform.png" alt="Cross platform" width="100%"></td>
</tr>
</table>
</details>

<details>
<summary><b>Live dashboard screenshots (real server run)</b></summary>
<br>
<table>
<tr>
<td width="50%"><img src="benchmarks/results/live_dashboard_screenshot_v2_20261215.png" alt="Dashboard screenshot" width="100%"></td>
<td width="50%"><img src="benchmarks/results/live_dashboard_console_20261215.png" alt="Dashboard console" width="100%"></td>
</tr>
</table>
</details>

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
