# MOSAIC — Usage

## Paths
- Model default: `~/open-discovery/torchless/models/smollm2-135m-q8_0.gguf`
  (override with env `MOSAIC_MODEL`).
- Python packages: numpy, regex (Torchless tokenizer). No torch/llama.cpp needed.

## Quick checks (from repo root)
```bash
python3 benchmarks/baseline_check.py --n 16        # oracle vs native + policy round-trips
python3 benchmarks/exp_workload_shift.py --repeats 5 --gen-per-seq 32 --prompt-repeat 2
python3 benchmarks/exp_crossover.py --iters 3      # run alone (no concurrent benchmarks)
python3 benchmarks/exp_ablations.py                # block-size / budget sweeps (Phase 7)
```

## Policies
`ram_only`, `static_ssd`, `static_zlib`, `static_fp16`, `static_int8`,
`static_recompute`, `adaptive`. Primary claims are lossless-only;
`--allow-lossy` enables FP16/INT8 tiers in the adaptive controller (claim C7).

## Outputs
Raw CSV/JSON (+ per-policy decision logs) in `benchmarks/results/`.
Summaries in `BENCHMARK_RESULTS.md`. Never edit raw results by hand.
