# MOSAIC Figure Index (Wave 1)

Regenerate all: `python3 research/figures/scripts/make_figures.py`
(machine-readable provenance per figure: `manifests/figXX_manifest.json`).

| Figure | Script | Exports | Source artifacts (results read-only) | Status |
|---|---|---|---|---|
| Fig 0 Cover art (decorative) | `fig00_cover.py` | final/ | none (artwork; block-grid motif) | ✅ ready |
| Fig 1 Architecture (redesigned, SVG-native) | `fig01_architecture.py` | final/{pdf,svg,png} | source inspection (no data); reference-style SVG rebuild v3; caption in fig01_caption.md; v1/v2 preserved in before/ |
| Fig 1 Dark variant | `fig01_dark.py` | final/ | same as Fig 1 (palette transform documented in manifest) | ✅ ready |
| Fig 2 H workload shift | `fig02_h_workload.py` | final/ | `workload_shift*_20261212_165523`, `workload_shift_v2_20261212_170718` (CSV+JSON) | ✅ ready |
| Fig 3 Controller behaviour | `fig03_controller.py` | final/ | H v2 decision logs (10,291), Exp B CSV/JSON/series, Exp J JSON | ✅ ready |
| Fig 4 Compression/quality | `fig04_compression_quality.py` | final/ | `exp_f_ppl_20261212_175541.json`, crossover CSV | ✅ ready (C7 FAIL shown) |
| Fig 5 Recompute vs SSD | `fig05_recompute_vs_ssd.py` | final/ | `crossover_20261212_171211.{csv,json}` | ✅ ready (L≤1024; see blocked) |
| Fig 6 Statistical evidence | `fig06_statistical_evidence.py` | final/ | H v1/v2 CSVs, `bootstrap_c1.json`, ablations CSV | ✅ ready |
| Fig 7 SSD patterns | `fig07_ssd_patterns.py` | final/ | `exp_e_20261212_180830.{csv,json}` | ✅ ready |
| Arch system/lifecycle/controller/pipeline | `fig08_architecture.py` | architecture/ | source inspection only (no data) | ✅ ready |

## Data-availability classification (verified 2026-12-12)
| Figure | Classification | Basis |
|---|---|---|
| Fig 1 architecture | DIAGRAM | source inspection (no experimental data) |
| Fig 2 H workload | DATA AVAILABLE | H v1/v2 CSV+JSON complete (35+35 rows) |
| Fig 3 controller | DATA AVAILABLE | H v2 decisions + Exp B + Exp J complete |
| Fig 4 compression | DATA AVAILABLE | PPL (175541) + crossover complete |
| Fig 5 recompute vs SSD | PARTIAL DATA | L=64-1024 crossover complete; L=2048/direct/logit in G2 rerun pending |
| Fig 6 statistics | DATA AVAILABLE | H CSVs + bootstrap + ablations complete |
| Fig 7 SSD patterns | DATA AVAILABLE | Exp E complete (36 cells) |
| arch_* diagrams | DIAGRAM | source inspection |
| (future) Exp A figures | DATA AVAILABLE, not yet generated | exp_A artifacts complete 19:18; Wave-2 pending authorization |
| (future) Exp I figures | DATA MISSING | Exp I crashed (restore failure, exp_i_run.log); no artifacts — rerun is main-agent scope |
| (future) Exp C/H2 figures | NOT YET (running) | queue active; files not consumed |

## Blocked / not generated in Wave 1 (with reasons)
- **G2 panels** (crossover L=2048, SSD direct-ish restore in G, per-method logit diffs):
  original G2 run crashed at CSV save (measurements not persisted). Script fixed
  (`fig_g2` fieldnames); rerun pending after remediation queue. Fig 5 therefore
  covers L=64–1024 from the original crossover only — no extrapolation.
- **Exp A figures** (stable-budget TTFT/ITL/accounted series): queue still running.
- **Exp C/I/H2 figures**: queue still running / not yet started at Wave-1 time.
- **TTFT/ITL distributions for H**: H artifacts record makespan + switch splits
  only (no per-token timestamps) — not generated; A/B/C remediation artifacts carry them.
- **1.7B panels**: experiment not run (runtime-blocked, documented in remediation plan).

## Statistical methods (manifests carry per-figure details)
- Bootstrap: paired-block resampling of repeat indices, ratio-of-medians,
  B=10,000, seed 20261212, percentile 95% CI (identical to `bootstrap_c1.json`;
  Fig 6 asserts agreement <1e-9).
- Medians/IQR: numpy median over repeats; n stated on every panel.
- PPL: teacher-forced NLL on fixed 256-token span (Exp F §4.3 method).

## Ultimate additions (2026-12-13)
- fig10_pareto — Pareto makespan vs SSD writes (H v2) + adaptive budget sweep. Script: scripts/fig10_pareto.py. Lossy = open markers (C7).
- fig11_residuals — Exp J held-out parity (log-log) + MAPE vs C8 thresholds (v3 worse). Script: scripts/fig11_residuals.py.
- fig12_oracle_overhead — C9 oracle EST bars + C4 p95 vs 5ms. Script: scripts/fig12_oracle_overhead.py.
All visually inspected; SVG/PDF/PNG + manifests in final/ + manifests/.
