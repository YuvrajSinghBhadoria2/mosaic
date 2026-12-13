# MOSAIC — Final Figure Index

Source of truth: research/figures/FIGURE_INDEX.md (+ FIGURE_PROVENANCE.json,
FIGURE_QA_REPORT.md, manifests/). Ultimate additions (Geometric Silence kit,
stored-data only, SVG/PDF/PNG + manifest each):
- fig10_pareto — makespan vs SSD writes (H v2, n=5) + adaptive budget sweep.
  Lossy policies open markers (C7 FAIL, reference only).
- fig11_residuals — Exp J held-out log-log parity + MAPE vs C8 thresholds;
  v3 refit shown worse (negative result plotted, not hidden).
- fig12_oracle_overhead — C9 oracle EST bars (hatched) + C4 p95 vs 5ms limit.
Generation: python3 research/figures/scripts/fig10_pareto.py (etc.). All
figures visually inspected this mission; overlaps fixed (see git history).
