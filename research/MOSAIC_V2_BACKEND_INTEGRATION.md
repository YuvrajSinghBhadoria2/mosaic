# MOSAIC V2 — Backend Integration (llama.cpp, real)

## What was built
- Minimal isolated patch to llama.cpp @76f186d: `llama_kv_copy_out/in`
  (research/llamacpp_kv_accessor.patch, 198 lines, 5 files). Default-false
  virtuals on llama_memory_i; real overrides only in llama_kv_cache.
  Orientation-agnostic ggml-stride copy, F32-only, rank<=2, kv_dim-validated,
  pos->cell via seq_pos_get. Unsupported memory types return false.
- Python backend `python/llamacpp_backend.py` (ctypes): by-value params
  structs (llama_model_params/llama_context_params/llama_batch — pointer
  passing segfaults), explicit ggml backend-path preload (discovery uses
  executable dir), CPU-only (n_gpu_layers=0), F32 KV, FA off, n_seq_max=1.
- Managed demo `benchmarks/demo_llamacpp.py`: prefill+gen -> snapshot to
  libmosaic -> demote (SSD / real controller enforce_budget / INT8) ->
  eviction-SIMULATED zeroing (llama has no per-block evict API; seq_rm would
  destroy positions — labelled) -> restore -> continue. RESULTS:
  ssd 24/24, adaptive 24/24 (controller demoted 623/990 blocks), int8 24/24
  on this prompt (NOT transparency evidence; C7 stands from PPL study).
- Multi-model sweep `benchmarks/exp_llama_sweep.py`: 135M-Q8, 1.7B-Q8,
  1.7B-Q4 adaptive arms all 24/24 tokens (n=1/arm labelled).

## Capability classification (per tier x backend)
| Tier | Torchless | llama.cpp (patched) |
|---|---|---|
| RAM retain | VERIFIED | VERIFIED (native cache) |
| Compress (zlib/fp16/int8) | VERIFIED (C7 FAIL int8) | VERIFIED mechanics (demo int8 round-trip; quality via Torchless PPL study) |
| SSD offload/restore | VERIFIED | VERIFIED (demo ssd arm 24/24) |
| Recompute replay | VERIFIED | NOT IMPLEMENTED in demo (token replay possible via seq_rm+re-decode; not demonstrated — do not claim) |
| Controller-driven demote | VERIFIED | VERIFIED (623 blocks demoted by real enforce_budget) |

Limits: single sequence; F32 KV only; unified KV cache only (ISWA/recurrent
unsupported -> copy returns false); full blocks only in demo (TPB=8 geometry);
patch must be reapplied on llama.cpp updates (build ~10 min CPU-only).
Build/load gotchas documented in llamacpp_backend.py docstring (by-value
structs, backend discovery path, tensor_split trap).
