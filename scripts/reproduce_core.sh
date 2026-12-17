#!/usr/bin/env bash
set -euo pipefail
# MOSAIC core reproduction (clean checkout). Does NOT require model/llama.cpp.
# Usage: bash scripts/reproduce_core.sh

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "==> Build (Release)"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4

echo "==> C++ tests (expect 213 passed, 0 failed)"
./build/mosaic_tests

echo "==> Fuzz smoke (no crash)"
./build/fuzz_smoke 1 50000

echo "==> Python compile checks"
python3 -m py_compile python/mosaic_server.py benchmarks/c4_slo_eval.py benchmarks/mosaic2_predictive_vs_reactive.py

echo "==> Done. Core evidence reproduced."
echo "For server/LLM artifacts, provide a patched libllama and a GGUF model; see research/MOSAIC2_REPRODUCIBILITY.md"
