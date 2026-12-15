"""Fig 10 FRONTIER — Pareto (Exp H v2) + budget sweep (ablations).
Data identical to fig10_pareto.py (load_h v2 + load_ablations); rendering only.
Lossy policies remain open markers (reference only); name-only labels."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data
from premium_style import (BG, INK, SUB, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK,
                           CHARCOAL, apply_frontier_style, style_axes, add_headline)


def leader(ax, xy, text, xytext, color=INK, fontsize=12, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
data.reset_provenance()
df, _summ = data.load_h("v2")
abl = data.load_ablations()

POL = {"ram_only": ("RAM only", GRAY_MID, "o", True), "static_ssd": ("static SSD", CHARCOAL, "s", True),
       "static_zlib": ("static Zlib", GRAY_DARK, "^", True), "static_fp16": ("FP16", GRAY_LIGHT, "o", False),
       "static_int8": ("INT8", GRAY_DARK, "P", False), "static_recompute": ("recompute", GRAY_MID, "X", True),
       "adaptive": ("adaptive", ACCENT, "*", True)}
ANCH = {"ram_only": (7, 3.4), "static_fp16": (7, 5.6), "static_int8": (7, 7.8),
        "static_zlib": (7, 10.0), "static_recompute": (7, 40.0), "adaptive": (52, 5.8),
        "static_ssd": (64, 9.0)}

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.30)
add_headline(fig, "Adaptive cuts SSD writes and makespan")

ax = axes[0]
style_axes(ax, "A  Makespan vs SSD writes", ylabel="Median makespan (s)")
med = df.groupby("policy")[["makespan_s", "ssd_bytes_written"]].median()
for pol, (lab, c, mk, lossless) in POL.items():
    x, y = med.loc[pol, "ssd_bytes_written"] / 1e6, med.loc[pol, "makespan_s"]
    print(f"{pol:18s} x={x:7.2f}MB y={y:6.3f}s")
    ax.scatter([x], [y], s=300 if mk == "*" else 140, marker=mk,
               color=c if lossless else "none", edgecolors=c, linewidths=1.7, zorder=5)
    leader(ax, (x, y), lab, ANCH[pol], color=c if pol != "static_fp16" else GRAY_DARK, fontsize=12)
ax.set_xlabel("Median SSD bytes written (MB)", fontsize=11.5)
ax.set_xlim(-4, 105); ax.set_ylim(1.6, 45)

ax = axes[1]
style_axes(ax, "B  Budget sweep, adaptive only", ylabel="Median makespan excl. prefill (s)")
bud = abl.dropna(subset=["tight_frac"])
xs, ys = [], []
for tf in sorted(bud.tight_frac.unique()):
    v = bud[(bud.tight_frac == tf) & (bud.policy == "adaptive")]["makespan_excl_prefill_s"]
    if len(v):
        xs.append(tf); ys.append(float(np.median(v)))
ax.plot(xs, ys, "-", color=ACCENT, marker="*", markersize=11, linewidth=2.2, zorder=3)
leader(ax, (xs[-1], ys[-1]), "adaptive", (xs[-1] - 0.02, ys[-1] + 0.10), color=ACCENT, fontsize=12, ha="right")
ax.set_xlabel("Tight budget fraction", fontsize=11.5)
ax.set_xlim(0.08, 1.08)

fig.savefig("research/figures/final/premium/fig10_pareto.png")
plt.close(fig)
print("saved fig10 frontier (supersedes EXP-03b single-panel pilot in premium/)")
