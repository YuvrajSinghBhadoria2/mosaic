# MOSAIC — Backend Compatibility Matrix (verified claims only)

| Backend | Status | Evidence | Limits |
|---|---|---|---|
| Torchless (vendored, AVX2 C kernel) | VERIFIED | oracle parity 12/12; token-exact tier round-trips; adapter smoke `benchmarks/smoke_adapter.py` PASS | macOS x86_64 AVX2+F16C+FMA only; single sequence/context (interleaved switching = preemption model); SmolLM2-135M primary, 1.7B probe/subset |
| llama.cpp / ggml | NOT IMPLEMENTED | `python/backend_adapter.py:LlamaCppBackend` raises NotImplementedError by design | No stable public per-(layer,token_range) KV accessor exists in this repo; port requires: ggml KV read/write API, GQA layout translation (n_kv_heads×head_dim), token-exactness oracle vs RAM baseline, then re-run C3/C6 gates |
| NumPy oracle (`vendor/torchless/model.py`) | REFERENCE ONLY | used for parity checks | Not a performance backend; labelled wherever used |

Contract: `python/backend_adapter.py:Backend` (load/prefill/step/get_kv_block/
set_kv_block/kv_dim/n_layers). Torchless `current_logits()` is a documented
Torchless-only convenience, not part of the minimal ABC. No other backend is
claimed. Linux/ARM/AVX-512: BLOCKED (no such hardware available here).
Model formats: GGUF Q8_0 verified; Q4_0 1.7B file present locally but NOT run
— not claimed.
