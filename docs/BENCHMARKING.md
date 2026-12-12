# MOSAIC — Benchmarking protocol

Full design: `research/EXPERIMENT_DESIGN.md` (pre-registered thresholds C1–C10).
Rules enforced by harness:
- Fixed: model file (SHA-256 logged), greedy decode, threads=4, same prompts,
  same generation lengths, identical snapshot/restore harness for all policies.
- Repeats ≥5 (primary), randomised policy order per repeat block; medians +
  ranges reported; all cells reported (no cherry-picking).
- Raw outputs (CSV/JSON + decision logs) in `benchmarks/results/`; summaries
  in `BENCHMARK_RESULTS.md`. Simulations/estimates labelled, never mixed with
  hardware measurements.
- Run benchmarks one at a time (no concurrent load). macOS page-cache state
  labelled (warm by default; F_NOCACHE via SSD tier flag where used).
- Correctness gate: lossless policies must be token-exact vs RAM-only
  reference or the timing cell is invalid (reported, not hidden).

Experiments: baseline_check (Phase 1), exp_crossover (G), exp_workload_shift
(H, primary C1), exp_ablations (block size, budget), stable/low-memory (A)
via workload_shift with ample-budget trace.
