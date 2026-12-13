# MOSAIC V2 — System Architecture (delta over FINAL_SYSTEM_ARCHITECTURE.md)

Backends (both real, verified token-exact lossless paths):
1. Torchless (v1.0/v1.1): vendored AVX2 engine, additive KV-accessor patch.
2. llama.cpp (V2): patched KV copy-out/in (research/llamacpp_kv_accessor.patch),
   python/llamacpp_backend.py; controller drives demotion via libmosaic C API.
Core unchanged: BlockManager (RAM/comp/SSD/dropped), codecs, EMA CostModel,
AdaptiveController v2, C ABI. V2 core changes: SSD atomic writes (tmp+rename+
dir fsync) + orphan-.tmp crash-recovery at init; stats residency fields;
portability fixes (PIC, includes, temp path) from Linux CI.
Capability matrix per tier/backend: MOSAIC_V2_BACKEND_INTEGRATION.md.
Experiment platform: benchmarks/orchestrator.py (+llama entries, evidence-hash guard).
Explorer: research/explorer/ (now incl. recorded live-demo section).
