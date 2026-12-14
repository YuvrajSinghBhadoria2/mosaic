# MOSAIC — Project Status

Full name: Memory-Orchestrated System for Adaptive Inference on CPUs.
Category: CPU-native LLM inference systems research.

## Current phase

COMPLETE (all achievable criteria verified 2026-12-12; see checklist below
and BENCHMARK_RESULTS.md for the honest C1 verdicts). Phases 0–8 executed:
audit → baseline → block manager/tiers/codecs/recompute → cost model +
controller (v1 overhead bug found+fixed, v2 re-measured) → integration →
workload-shift/crossover/ablation experiments → release docs + fresh-build
and sanitizer gates. Remaining open items are documented limitations /
future work (KNOWN_ISSUES.md), not blockers: held-out MAPE (C8), INT8
perplexity (C7), 1.7B spot-check, Linux/io_uring + llama.cpp backends.

## Verified facts (this machine, measured directly)

- Workspace `/Users/apple/llm inferene cpu` was EMPTY at mission start
  (only `.opencode/` present; not a git repo). No MOSAIC code pre-existed.
- Torchless exists OUTSIDE the workspace at `~/open-discovery/torchless`
  (Python orchestration + C AVX2 kernel `kernels/q8_gemv.c`, 1342 lines).
  Smoke test re-run this session: PASS (`python3 smoke.py`).
- llama.cpp exists at `~/open-discovery/llama.cpp` @ `76f186d` (231 MB source).
- Hardware: MacBookPro16,1, Intel Core i7-9750H @2.6 GHz, 6 physical /
  12 logical cores, 16 GiB RAM, AVX2+F16C+FMA present, AVX-512 absent,
  macOS 26.7.3 (Darwin 25.6.0 x86_64), clang 21.0.0, cmake 4.4.4, Python 3.13.7,
  numpy 2.2.6. Data volume 224 GiB, 56 GiB free at audit time.
- SmolLM2-135M GGUF dims (parsed): 30 layers, n_embd 576, 9 Q heads / 3 KV
  heads, head_dim 64, kv_dim 192, vocab 49152, ctx 8192.
  KV footprint fp32 = 30 layers × 192 × 2 (K+V) × 4 B = 46,080 B/token.
- zlib available (SDK header + `/usr/lib/libz`). gtest present under
  miniconda but MOSAIC will use a dependency-free test runner for reproducibility.

## Backend decision (summary; full rationale in DECISIONS.md)

Selected: Torchless (option A), vendored into `vendor/torchless/` with a
minimal, documented patch exposing KV-cache accessors. llama.cpp rejected
for the first milestone (integration cost, opaque ggml KV API); kept as a
future portability backend.

## Completion criteria (mission §16)

- [x] Repository audit completed (docs/REPO_AUDIT.md)
- [x] Hardware capabilities documented (docs/HARDWARE.md)
- [x] Prior-art review completed (research/LITERATURE_REVIEW.md 889 lines,
      RELATED_WORK_MATRIX.md, EXPERIMENT_DESIGN.md C1–C10, NOVELTY_HYPOTHESIS.md)
- [x] Backend selected and justified (DECISIONS.md D1)
- [x] Reproducible baseline established (baseline_check.py: oracle 12/12)
- [x] KV-cache block manager implemented (Phase 2; 68 C++ tests pass)
- [x] RAM management implemented (accounted budgets + pressure monitor)
- [x] SSD tier implemented (POSIX+crc32, corruption/failure tests pass)
- [x] Compression implemented and validated (Raw/Zlib exact, FP16/INT8 bounded)
- [x] Recomputation implemented and validated (real prefix replay, token-exact)
- [x] Adaptive cost model implemented (EMA-calibrated, decision log)
- [x] Adaptive policy integrated with inference (driver switch round-trips)
- [x] Workload-shift experiments completed (v1+v2, 5 repeats × 7 policies,
      crossover Exp G, ablations; raw CSV/JSON in benchmarks/results/)
- [x] Static baselines compared (C1: PASS vs lossless-compliant SSD 0.80× in v2;
      FAIL vs lossy INT8 1.96× — reported honestly, see BENCHMARK_RESULTS.md)
- [x] Ablation studies completed (block size 8–64, budget 15–100%)
- [x] Correctness and safety tests pass (C++ 68/68 incl. ASan/UBSan; all
      policies token-exact 64/64; SSD crc corruption + write-failure tests)
- [x] Performance measurements reproduced (v1→v2 controller fix re-measured;
      crossover independent microbenchmark corroborates recompute verdict)
- [x] Documentation completed (docs/* + README with measured numbers)
- [x] Research paper draft completed (research/PAPER_DRAFT.md with results)
- [x] Known limitations disclosed (KNOWN_ISSUES.md incl. C7/C8 partial)
- [x] Fresh checkout/build procedure verified (clean build_fresh 68/68, 2026-12-12)

## Factory/audit addendum (2026-12-14)

The "COMPLETE" phase verdict above is the 2026-12-12 snapshot. A later
forensic audit (`research/MOSAIC_COMPLETE_ISSUE_REGISTER.md`, AUD-01..21)
and the Software Factory (`factory/`) found additional defects. As of
2026-12-14 all AUD-01..25 fixes are implemented and verified in isolated
local worktrees (not yet integrated/pushed — merge requires authorization);
fuzz harness added (GAP-04); baseline + crossover reproduced fresh
(EXP-01/02); workload-shift fresh reproduction blocked on run window
(EXP-03). Publication readiness remains NOT established (C7/C8 FAIL,
Linux-full/ARM64 unvalidated). See `research/MOSAIC_FINAL_*.md`.

## Blockers

- None technical at audit time. Note: Torchless `check_greedy.py` needs
  `/tmp/ref` (not present); MOSAIC uses Torchless-internal oracles
  (NumPy model vs native Fwd, RAM-only vs managed decode) instead.
- macOS has no Linux perf counters; CPU cycles/cache misses will be
  reported as unavailable unless verified (see KNOWN_ISSUES.md).
