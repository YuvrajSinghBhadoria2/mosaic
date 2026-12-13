# MOSAIC — Final System Architecture

C++17 core `libmosaic` (include/mosaic/, src/):
- **BlockManager** — blocks keyed (seq, layer, token_range); tiers RAM /
  compressed-RAM / SSD (POSIX, header+crc32, fsync) / dropped-recomputable
  (token ids retained); accounted-KV budget is a hard constraint.
- **Codecs** — Raw, Zlib (lossless), FP16 (near-lossless), INT8 (lossy, C7 FAIL).
- **CostModel** — EMA-calibrated per-action costs (seconds); decision log CSV.
- **AdaptiveController v2** — single-pass greedy min predicted
  restore-cost/byte; hysteresis + min-residency; ranking compute instrumented
  (C4 p50/p95/mean in stats JSON; residency fields ram_utilization/tier_*_bytes
  added on ultimate branch, additive only).
- **PressureMonitor / HwInfo** — macOS verified; Linux /proc path untested.
Backend: vendored Torchless (`vendor/torchless/`, additive KV-accessor patch:
q8_ctx_kcache/vcache/kv_dim/capacity/n_layers getters). Driver:
`python/mosaic_driver.py` (demoted-set cache since v1.1 removes per-step
get_meta queries). Adapter: `python/backend_adapter.py` (see
FINAL_BACKEND_COMPATIBILITY.md). Diagrams: fig01 + arch_* in research/figures/.
Failure semantics: crc mismatch rejects SSD reads; write-failure injection
tested; recompute only from retained token ids via real prefix replay.
