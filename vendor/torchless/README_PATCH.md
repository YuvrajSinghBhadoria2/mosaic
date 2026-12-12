# Vendored Torchless — MOSAIC patch notes

Source copied verbatim from `~/open-discovery/torchless` (upstream untouched)
on 2026-12-12: `kernels/q8_gemv.c`, `kernels/q8lib.py`, `gguf.py`,
`tokenizer.py`, `model.py`, `engine.py`, `ops.py`.

## The ONLY kernel change (additive, end of q8_gemv.c)
Five accessors exposing existing `q8_ctx` fields:
`q8_ctx_kcache`, `q8_ctx_vcache`, `q8_ctx_kv_dim_get`,
`q8_ctx_capacity_get`, `q8_ctx_n_layers_get`.
No forward/attention/GEMV logic changed. `q8lib.py` gains matching ctypes
bindings and `Fwd.kcache_array/vcache_array` numpy views (zero-copy).

## Why
MOSAIC must snapshot/restore KV blocks between decode steps for sequence
switching and tier placement. Upstream exposes no KV pointer, so without
accessors MOSAIC could not observe real KV at all.

## Build
`cmake -B build && cmake --build build` builds `build/libq8.dylib`
(clang -O3 -mavx2 -mf16c -mfma). Copy/symlink it next to `q8lib.py`:
`cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib`

## License / attribution
Torchless: see upstream repo. MOSAIC uses it as the selected backend
(DECISIONS.md D1); vendoring keeps MOSAIC builds reproducible without
depending on files outside this workspace.
