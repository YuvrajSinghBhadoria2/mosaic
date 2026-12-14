# MOSAIC V3 — Phase A Baseline Reproduction (2026-12-13)

Environment: MacBookPro16,1, Intel i7-9750H 6C/12T, 16 GiB, macOS 26.7.3
(25G342), page size 4096, workspace disk 47 GiB free (224 GiB /
APFS), clang 21.0.0, Release (no extra CXX flags), Python 3.13.7.
llama.cpp @76f186df71a41abb3ee20fffedee31ca5dbc7d9f + patch
research/llamacpp_kv_accessor.patch sha256 47e1da0b63310443...
(main branch of v3 work builds on cb321af).
Models: smollm2-135m-q8_0 (138 MB, sha256 in v1 manifest),
smollm2-1.7b-q8_0/q4_0 local only.

Reproduced this session (fresh runs, not cached results):
- cmake Release build exit 0; mosaic_tests 136 passed, 0 failed.
- orchestrator validate PASS (frozen tag intact, add-only).
- test_reclamation_faults.py 6/6 PASS (artifacts 141645-fail-history + 143924-pass).
- exp_reclamation.py cycles=1: arms A/B/C/D tokens match; C -62.5MB, D -117MB
  demote->reclaim resident deltas reproduced (full 3-cycle runs in V2.1 artifacts).
- Explorer regenerated from artifacts.
- Deterministic CI on research/mosaic-v3 green (e.g. run 49091291118).

Known baseline defects found during reproduction (fixed in V3):
- prefill_batch did not sync per-seq positions after multi-seq refactor
  (caught by Linux CI; fixed + regression-checked locally).
- MOSAIC_LLAMA_LIB/ggml dlopen names were macOS-only (fixed platform-aware).
