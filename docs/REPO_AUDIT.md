# MOSAIC — Repository Audit (Phase 0)

## Workspace as found
`/Users/apple/llm inferene cpu` contained ONLY `.opencode/` (loop state).
Not a git repository. No prior MOSAIC code, no torchless/, no models inside
the workspace. Conclusion: greenfield isolation is trivially satisfied;
nothing existing is overwritten. MOSAIC is created here from scratch.

## Related code found OUTSIDE the workspace (verified by reading source)

### ~/open-discovery/torchless (5.2 GB incl. models) — primary candidate
Layout (source-verified):
- `kernels/q8_gemv.c` (1342 lines): AVX2 Q8_0/Q4_0 GEMV/GEMM kernels +
  persistent thread pool + full single-token C forward (`q8_forward`) and
  batched forward (`q8_forward_batch`, speculative verifier). KV cache:
  flat fp32 arrays `kcache/vcache [n_layers][cap][kv_dim]` in `q8_ctx`,
  appended by memcpy per token, read by `attention_row`. No paging, no
  compression, no offload, no preemption — ctx is single-sequence.
- `kernels/q8lib.py` (214 lines): ctypes bindings; class `Fwd` wraps
  `q8_ctx_create/set_layer/set_embed/q8_forward/q8_forward_batch`, builds
  ctx from GGUF metadata. No KV accessors exported (patch point for MOSAIC).
- `model.py` (241 lines): NumPy oracle forward; per-layer `cache_k/cache_v`
  (cap, kv_dim) fp32 arrays, GQA+RoPE+SwiGLU. This is the correctness oracle
  and the no-AVX2 fallback path.
- `engine.py`, `gguf.py` (GGUF v2/v3 parser, mmap, dequant), `tokenizer.py`
  (byte-BPE from GGUF metadata), `ops.py` (rms_norm/silu/rope).
- Benchmarks: bench_roofline.py, bench_vs_llamacpp.py, bench_quant.py,
  bench_batch_cost.py, bench_decode.py, spec_decode.py, demo.py,
  tools/roofline.c, kernels/microbench.c.
- Models present: smollm2-135m-q8_0 (138 MB), smollm2-1.7b-q8_0 (1.7 GB),
  smollm2-1.7b-q4_0 (920 MB), minicpm5-2b-q8_0 (2.5 GB).
- Verification re-run this session: `python3 smoke.py` PASS.
  Upstream README claims 64/64 greedy parity vs llama.cpp (135M) and
  1.10–1.16× decode at 4 threads on this machine class; scripts
  `check_greedy.py` need `/tmp/ref` (absent) so MOSAIC re-verifies with
  internal oracles (NumPy vs native; managed vs RAM-only).

### ~/open-discovery/llama.cpp @76f186d (231 MB)
Stock llama.cpp/ggml. Functional CPU backend, but MOSAIC block-tier
integration would go through ggml's KV/graph machinery — large, opaque,
high regression risk on this machine. Not selected for v1 (DECISIONS D1).
Revisit as portability backend after core controller is validated.

### ~/open-discovery/cpu-tiny-llm
Only a `.venv/` — no source. Ignored.

### ~/open-discovery/llm-inference-blog/torchless
Blog HTML/assets about Torchless. Documentation value only.

## Reusable components inventory
| Component | Source | MOSAIC use |
|---|---|---|
| AVX2 Q8_0/Q4_0 GEMV + thread pool | torchless kernels/q8_gemv.c | decode kernel (vendored) |
| Full C forward (single + batch) | q8_gemv.c `q8_forward/batch` | prefill replay + decode |
| NumPy oracle forward | model.py | correctness oracle / fallback |
| GGUF parser + dequant | gguf.py | model loading (Python driver) |
| Byte-BPE tokenizer | tokenizer.py | prompts |
| ctypes Fwd wrapper | kernels/q8lib.py | driver API (+ MOSAIC accessors) |
| Roofline/microbench tools | tools/roofline.c, kernels/microbench.c | hardware calibration reference |
| GGUF models | torchless/models/ | SmolLM2-135M primary; 1.7B optional |

## Missing functionality (must be built by MOSAIC)
KV block abstraction/paging; RAM budget accounting + pressure sensing;
compression tier for KV (none exists — weight quantization ≠ KV compression);
SSD tier for KV; recomputation-as-restore path (forward_batch exists but is
not wired as a KV restore mechanism); adaptive controller + cost model;
sequence switching/preemption; decision logging; benchmark harness with
baselines; C++ test suite.

## Backend decision
Option A (Torchless) — see DECISIONS.md D1 for full rationale, risks, and
the exact patch surface (KV accessors only).
