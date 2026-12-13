# MOSAIC V2 — Reproduction Guide

## Core (deterministic)
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DMOSAIC_BUILD_TORCHLESS=OFF
    cmake --build build -j && ./build/mosaic_tests   # 136 passed
    python3 benchmarks/orchestrator.py validate      # frozen integrity
CI (Linux): .github/workflows/ci.yml — last verified run 49085764671 PASS.

## llama.cpp backend (patched build, ~10 min, CPU-only)
    # in ~/open-discovery/llama.cpp @76f186d:
    git apply research/llamacpp_kv_accessor.patch
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON \
      -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF \
      -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_APP=OFF -DLLAMA_BUILD_COMMON=OFF \
      -DGGML_METAL=OFF -DGGML_BLAS=OFF -DLLAMA_CURL=OFF
    cmake --build build -j12 --target llama
    python3 benchmarks/demo_llamacpp.py        # SSD/adaptive/INT8 arms vs unmanaged
    python3 benchmarks/exp_llama_sweep.py      # 3-model adaptive subset (n=1)
Models (local, not vendored): ~/open-discovery/torchless/models/smollm2-{135m,1.7b}-q{8_0,4_0}.gguf

## Figures / explorer
    python3 research/figures/scripts/fig13_cross_model.py   # likewise fig10-12
    python3 research/figures/scripts/qa_check.py             # expect 19/19 PASS
    python3 research/explorer/build_explorer.py              # regenerates index.html from artifacts
