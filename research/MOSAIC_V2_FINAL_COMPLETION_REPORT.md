# MOSAIC V2.0 — Final Completion Report

Branch: research/mosaic-v2. Frozen mosaic-v1.0=144094b intact; results add-only.
Verdict: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED (C7/C8 FAIL retained).

## Acceptance (§15)
CORE ENGINE: PASS — real block lifecycle on two backends; SSD atomic+CRC;
  failure injection + orphan recovery tested (136 checks).
INFERENCE: PASS — llama.cpp (patched) + Torchless execute real models;
  token correctness 24/24 lossless arms x3 models; adaptive demotion real.
RESEARCH: PARTIAL — orchestrator/explorer/evidence complete; cross-model
  n=1 labelled; primaries n=5 single-machine (historical).
PLATFORM: PASS — explorer (+live section), CLI, docs, figures QA 19/19.
ENGINEERING: PASS — clean builds macOS; Linux CI PASS (49085764671);
  ASan/TSan from v1.1 (not re-run this mission — stated, not implied).
PORTABILITY: PARTIAL — Linux build/tests PASS in CI; Linux benchmarks +
  llama runtime on Linux NOT TESTED; ARM BLOCKED (no hardware).

## Key deliverables
Patch: research/llamacpp_kv_accessor.patch. Backend: python/llamacpp_backend.py.
Demo: benchmarks/demo_llamacpp.py + results/demo_llamacpp_20261213_133601.json.
Sweep: benchmarks/exp_llama_sweep.py + exp_llama_sweep_20261213_133749.json.
Fig13 + QA 19/19. CI green on Linux (build+tests+validate scope only). Docs: MOSAIC_V2_* (10 files).
Exact refs: branch research/mosaic-v2 (see git log); run: MOSAIC_V2_REPRODUCTION_GUIDE.md.
