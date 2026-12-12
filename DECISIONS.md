# MOSAIC — Decision Log

## D1. Backend: Torchless (option A), vendored with minimal patch

Context (verified by source inspection, see docs/REPO_AUDIT.md):
- Torchless `kernels/q8_gemv.c` (1342 lines) implements a full C forward pass:
  embedding dequant, RMSNorm, fused QKV dispatch, RoPE, GQA attention over a
  flat fp32 KV cache `kcache/vcache [n_layers][cap][kv_dim]`, SwiGLU, LM head.
  `model.py` provides a NumPy oracle with per-layer `cache_k/cache_v`.
  Claimed (upstream README) and smoke-verified here: greedy parity vs
  llama.cpp on this exact machine. Models present: SmolLM2-135M/1.7B
  Q8_0/Q4_0, MiniCPM5-2B.
- llama.cpp @76f186d is present but integrating MOSAIC tiers requires working
  through ggml graph/KV internals — high integration cost, opaque block access.

Decision: MOSAIC integrates with Torchless. The kernel source is COPIED to
`vendor/torchless/kernels/q8_gemv.c` (upstream untouched) with one additive,
documented patch: public accessors `q8_ctx_kcache/q8_ctx_vcache/q8_ctx_kv_dim/
q8_ctx_cap/q8_ctx_n_layers` so MOSAIC can snapshot/restore KV blocks.
No other kernel behavior changes. Rationale: correctness first, smallest
inspectable surface, already validated on target hardware, AVX2 path matches
the machine (feature-detected at runtime by MOSAIC; kernel requires
AVX2+F16C+FMA — MOSAIC will REFUSE to run the C decode path if absent and
fall back to the NumPy oracle path for correctness experiments, labelled).

Risk accepted: Python orchestration overhead is inside MOSAIC measurements
for decode steps; MOSAIC adds its own C++ decision overhead measurement
separately (controller time is timed inside the C++ core and reported).

## D2. MOSAIC core language: C++17, single library, no external deps beyond zlib

Portable POSIX storage (open/pwrite/pread/fsync), no Linux-only APIs in v1.
zlib (system libz on macOS/Linux) used ONLY for the lossless codec.
Tests: dependency-free custom runner (gtest exists locally but pinning a
vendored framework hurts fresh-build reproducibility; revisit if needed).

## D3. KV block granularity and integration semantics

Block = (sequence, layer, token_range). Default 16 tokens/block.
Torchless attention reads the full prefix from its flat cache every step, so:
- Active sequence: all prefix blocks materialized in ctx before each step.
- Sequence switch-out: driver snapshots blocks from ctx into MOSAIC tiers;
  controller places dormant blocks (RAM / compressed-RAM / SSD / dropped-for-
  recompute) under the current RAM budget.
- Switch-in: blocks restored (decompress / SSD read / prefix replay).
- Mid-decode pressure: early blocks may be kept compressed and re-materialized
  per step; per-step overhead is measured honestly (expected to lose vs retain
  when RAM is sufficient — that is a falsifiable outcome, not a bug).

Recomputation validity rule: a block may be dropped only if the sequence's
token ids from position 0..block_end-1 are retained (they always are — token
ids are tiny and counted in accounting). Replay uses the real Torchless
forward (token-by-token `q8_forward`), never embedding-only reconstruction.

## D4. Cost model unit discipline

All costs in seconds (predicted wall time to satisfy next access + holding
cost over expected interval). Opportunity cost of RAM retention is expressed
as a time-equivalent penalty only via the budget constraint (hard constraint),
not added to latency costs — constraints (RAM budget, quality) are enforced
as constraints; objective is expected end-to-end time. See docs/ARCHITECTURE.md.

## D5. Hardware feature detection

MOSAIC never assumes AVX2/AVX-512/cores/RAM/SSD speed. `hw_probe` +
`mosaic::HwInfo` use cpuid (x86_64), sysctl (macOS), /proc/meminfo (Linux),
and live micro-measurements (memcpy bandwidth, SSD rw) for calibration.
Default Torchless execution path requires AVX2+F16C+FMA (checked); scalar
fallback = NumPy oracle (slower, labelled simulation-adjacent? No — it is a
real measurement of a different path and will be labelled as such).
