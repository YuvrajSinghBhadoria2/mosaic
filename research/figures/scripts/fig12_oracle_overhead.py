"""Fig 12 — Oracle gap (C9, labelled estimates from stored analysis) and
controller overhead (C4 probe). Oracle bars are ESTIMATES reconstructed
from switch logs (see STATISTICAL_VALIDATION) — hatched + labelled EST,
never presented as measured runs."""
from __future__ import annotations
import glob, json, sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, VERMILION, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
c9p = sorted(glob.glob("benchmarks/results/analysis_c9_c8v2.json"))[-1]
data._record(__import__("pathlib").Path(c9p).resolve())
C9 = json.loads(open(c9p).read())["C9"]
rep = C9["per_rep"]
med_adp = float(np.median([r["adaptive_s"] for r in rep]))
med_lo = float(np.median([r["oracle_lossless_est_s"] for r in rep]))
med_any = float(np.median([r["oracle_any_est_s"] for r in rep]))
c4p = sorted(glob.glob("benchmarks/results/probe_c4_*.json"))[-1]
data._record(__import__("pathlib").Path(c4p).resolve())
c4 = json.loads(open(c4p).read())

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
ax = axes[0]; paper_ax(ax, ygrid=True)
xs = np.arange(3); w = 0.62
vals = [med_lo, med_adp, med_any]
cols = [SLATE, INK, VERMILION]
labels = ["lossless EST", "adaptive", "any EST"]
bars = ax.bar(xs, vals, width=w, color=cols, zorder=3)
bars[0].set_hatch("///"); bars[2].set_hatch("///")
for x, v, lab in zip(xs, vals, labels):
    ax.text(x, v + 0.08, f"{v:.2f}s", ha="center", fontsize=11.5, color=INK)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=10.5)
ax.set_ylabel("Median seconds (n=5 reps)")
ax.set_ylim(0, max(vals) * 1.32)
ax.text(0.02, 0.96, f"{med_adp/med_lo:.2f}x vs lossless PASS · {med_adp/med_any:.2f}x vs any FAIL",
        transform=ax.transAxes, ha="left", va="top", fontsize=10, color=INK)
panel_head(ax, "A", "Oracle gap — hatched = estimate")

ax = axes[1]; paper_ax(ax, ygrid=True)
p95_ms = c4["decision_p95_s"] * 1e3
frac = c4["compute_frac_of_wall"] * 100
ax.barh([1], [5.0], height=0.35, color=SLATE, alpha=0.35, zorder=2)
ax.barh([1], [p95_ms], height=0.35, color=TEAL, zorder=3)
ax.text(p95_ms + 0.12, 1, f"p95 {p95_ms:.2f} ms/call", fontsize=11.5, color=TEAL, va="center")
ax.text(5.12, 1, "C4 limit 5 ms", fontsize=10.5, color=SLATE, va="center")
ax.set_yticks([]); ax.set_xlim(0, 8.2); ax.set_ylim(0.3, 1.9)
ax.set_xlabel("Decision compute per enforce_budget() call (ms)")
ax.text(0.02, 0.06, f"compute = {frac:.3f}% of wall (≤2% leg PASS) · {c4['per_decision_amortized_us']:.1f} µs/decision",
        transform=ax.transAxes, fontsize=10.5, color=INK, va="bottom")
panel_head(ax, "B", "Controller overhead (C4 probe)")

man = export.save_figure(fig, "fig12_oracle_overhead", {
    "stats_method": "medians over stored C9 per-rep records (n=5); oracle values are labelled estimates",
    "data_availability": "DATA AVAILABLE (analysis_c9_c8v2.json + probe_c4 json)",
    "n": "C9 n=5 reps; C4 probe single live run (instrumented, see probe_c4.py)"})
plt.close(fig)
print("saved fig12", med_adp / med_lo, med_adp / med_any)
