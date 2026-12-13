# MOSAIC V3 — Limitations (explicit)
1. Linux runtime validated on a tiny random GGUF (12 layers) on a GH runner;
   full 135M Linux benchmark NOT run (model download blocked here; tiny
   geometry 50MB KV vs 189MB macOS — mechanism identical, magnitudes differ).
   Linux VmHWM (peak) does not drop after reclaim by definition; resident does.
2. Multi-request: 2 sequences, interleaved on one decode path; no concurrent
   decode threads; reclaim only between decode steps. n_seq_max>2 untested.
3. Policy replay: schedule-derived trace (attention reads active seq's full
   KV). cost_adaptive in replay is a schedule-aware heuristic stand-in —
   NOT the deployable controller (real controller evidence = reclamation arm D
   enforce_budget runs). Oracle is non-deployable bound only.
4. SSD single-file layout: comparative evidence (Exp E) exists; implementation
   deferred — per-block+atomic-rename remains the shipped layout.
5. C7 untouched (FAIL preserved). C8 bias-correction hypothesis REJECTED
   exploratory (L-dependent bias); no new calibration run justified.
6. ARM, AVX-512, Linux full-model benchmarks: BLOCKED (no hardware/download).
7. Patch applies to llama.cpp @76f186d only; rebase needed per upstream.
