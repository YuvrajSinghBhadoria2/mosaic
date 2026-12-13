"""Fig 10 — Pareto view (Exp H v2) + budget sweep (ablations).
Honest axes: x = median SSD bytes written (MB), y = median makespan (s),
n=5 per policy. Lossy policies (fp16/int8) drawn open and labelled
NOT quality-equivalent (C7 FAIL) — Pareto only over the lossless set is
the valid reading; lossy points are reference-only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, VERMILION, AMBER, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
df, _summ = data.load_h("v2")
abl = data.load_ablations()

POL = {"ram_only": ("RAM only", SLATE, "o", True), "static_ssd": ("static SSD", TEAL, "s", True),
       "static_zlib": ("static zlib", SLATE, "^", True), "static_fp16": ("FP16 (lossy)", AMBER, "o", False),
       "static_int8": ("INT8 (lossy)", AMBER, "P", False), "static_recompute": ("recompute", VERMILION, "X", True),
       "adaptive": ("adaptive", INK, "*", True)}

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
ax = axes[0]; paper_ax(ax, ygrid=True)
med = df.groupby("policy")[["makespan_s", "ssd_bytes_written"]].median()
OFF = {"ram_only": (10, 14), "static_fp16": (12, -30), "static_int8": (12, 2),
       "static_zlib": (10, 6), "static_recompute": (10, 2), "adaptive": (10, 14), "static_ssd": (-34, -28)}
for pol, (lab, c, mk, lossless) in POL.items():
    x, y = med.loc[pol, "ssd_bytes_written"] / 1e6, med.loc[pol, "makespan_s"]
    ax.scatter([x], [y], s=170 if mk == "*" else 80, marker=mk, color=c if lossless else "none",
               edgecolors=c, linewidths=1.6, zorder=5)
    dx, dy = OFF[pol]
    ax.annotate(f"{lab}\n{y:.1f}s", (x, y), textcoords="offset points", xytext=(dx, dy),
                fontsize=10.5, color=c, va="center")
ax.set_xlabel("Median SSD bytes written (MB)")
ax.set_ylabel("Median makespan (s)")
ax.set_xlim(-4, 105); ax.set_ylim(1.6, 45)
ax.text(0.98, 0.97, "open markers = lossy (C7 FAIL, ref. only)", transform=ax.transAxes,
        fontsize=10, color=AMBER, ha="right", va="bottom")
panel_head(ax, "A", "Pareto: makespan vs SSD writes (H v2, n=5)")

ax = axes[1]; paper_ax(ax, ygrid=True)
bud = abl.dropna(subset=["tight_frac"])
for pol, lab in (("adaptive", "adaptive"),):  # budget ablation stored adaptive-only (n=2/cell)
    xs, ys = [], []
    for tf in sorted(bud.tight_frac.unique()):
        v = bud[(bud.tight_frac == tf) & (bud.policy == pol)]["makespan_excl_prefill_s"]
        if len(v):
            xs.append(tf); ys.append(float(np.median(v)))
    c, mk = (INK, "*") if pol == "adaptive" else (TEAL, "s")
    ax.plot(xs, ys, "-", color=c, marker=mk, markersize=9, linewidth=1.8)
    ax.text(xs[-1] - 0.02, ys[-1] + 0.06, lab, fontsize=11, color=c, va="bottom", ha="right")
ax.set_xlabel("Tight budget fraction")
ax.set_ylabel("Median makespan excl. prefill (s)")
ax.set_xlim(0.08, 1.08)
panel_head(ax, "B", "Budget sweep: adaptive (ablations, n=2/cell)")

man = export.save_figure(fig, "fig10_pareto", {
    "stats_method": "per-policy medians over n=5 repeats (H v2); ablation cells n=2",
    "data_availability": "DATA AVAILABLE (workload_shift_v2 + ablations complete)",
    "n": "H v2 n=5/policy; ablations n=2/cell", "honesty_note": "lossy policies open markers, reference only (C7 FAIL)"})
plt.close(fig)
print("saved fig10")
