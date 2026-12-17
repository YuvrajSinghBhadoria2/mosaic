# MOSAIC — Reproducibility (clean-checkout oriented)

Date: 2026-12-17. Scope: how to reproduce the core MOSAIC evidence and the MOSAIC2 C2/C3/C4 artifacts that exist. No claims beyond recorded evidence.

## 1) Environment
- Reference machine class: 2017 Intel i7 MacBook, 6C/12T, 16 GB RAM, macOS, AVX2, CPU-only. Linux evidence used Colima/Docker Ubuntu 22.04 guest.
- Dependencies: CMake + C++17 compiler + zlib; Python 3.10+ with numpy; patched llama.cpp build (libllama) for server experiments; SmolLM2-135M Q8_0 GGUF model.
- Model acquisition (not redistributed here): SmolLM2-135M-Instruct Q8_0 GGUF (Hugging Face). Record SHA256 before runs (see freeze record in `research/MOSAIC2_EXPERIMENT_PLAN.md`).

## 2) Build (core)
```bash
bash scripts/reproduce_core.sh
# or manually:
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4
./build/mosaic_tests          # expect: 213 passed, 0 failed
./build/fuzz_smoke 1 50000    # expect: no crash
```

ASan/UBSan (optional):
```bash
cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug -DMOSAIC_SANITIZERS=ON
cmake --build build-asan -j4
./build-asan/mosaic_tests
```

## 3) Server / MOSAIC2 runs
Server (macOS, patched libllama):
```bash
MOSAIC_LLAMA_LIB=/path/to/libllama.dylib \
python3 python/mosaic_server.py --model /path/to/smollm2-135m-q8_0.gguf \
  --port 18080 --pool 8 --threads 1 --max-sessions 8 --total-ram-budget-mb 384
```
Flags: `--predictor-v2` (frozen pilot config), `--psi-budget` (Linux PSI coupling; no-op when PSI unavailable), `--slo-scheduling` (minimal interactive-priority admission).

## 4) Key artifacts / commands

| Item | Command / source | Artifact |
|---|---|---|
| C2 confirmatory (frozen) | `python3 /tmp/mosaic2_confirmatory.py` (9 blocks, seed 20261217; see manifest) | `benchmarks/results/mosaic2_confirmatory_20261217_144934.json`, `mosaic2_c2_confirmatory_verdict_20261217.json` |
| C2 trace/refs | `benchmarks/mosaic2_trace.py` / `benchmarks/mosaic2_predictive_vs_reactive.py --gen-references` | `benchmarks/manifests/mosaic2_trace_v1.json`, `benchmarks/results/mosaic2_trace_references.json` |
| C3 Linux PSI signal | `colima ssh -- cat /proc/pressure/memory` | `benchmarks/results/mosaic2_psi_live_validation_20261217.json` |
| C3 e2e (partial) | Docker Ubuntu 22.04 with linux-built libllama/libmosaic; server+hog in guest | `benchmarks/results/mosaic2_c3_psi_linux_e2e_20261217.json` |
| C4 SLO eval | `python3 benchmarks/c4_slo_eval.py` | `benchmarks/results/mosaic2_c4_slo_eval_20261217.json` |
| Scheduler 32 | `python3 benchmarks/test_scheduler32.py` | `benchmarks/results/scheduler32_*.json` |
| Soak | `python3 benchmarks/test_soak.py` | `benchmarks/results/soak_*.json` |

## 5) Reproduction limits / honest caveats
- C2 is a **FAIL** under frozen protocol (do not reinterpret as PASS).
- C3 proves PSI readability + server wiring in Linux; not a convincing PSI-driven budget transition (pressure window too weak/short for avg60 coupling).
- C4 shows no SLO protection benefit under contention eval (0 violations in both arms).
- 16 GB RAM: do not claim 32 sessions x 32K context. Follow ladder (many short sessions; long-context single-session).
- Paper figures/tables in `research/paper_rebuild/` must be reconciled to these final 2.0 results before any release claiming 2.0 outcomes.

## 6) Clean-checkout checklist
- [ ] clone repo + checkout release commit
- [ ] build core + run 213 C++ tests + fuzz smoke
- [ ] obtain model (record SHA256)
- [ ] build/provide patched libllama
- [ ] rerun selected artifacts (scheduler32/soak/C4) on same-class hardware
- [ ] verify paper claims match `research/MOSAIC2_FINAL_RESULTS.md`
