"""Fig 12 FRONTIER — oracle gap (C9 estimates) + controller overhead (C4).
Data identical to fig12_oracle_overhead.py; rendering only.
Oracle bars stay hatched (estimates, never measured runs)."""
from __future__ import annotations
import glob, json, sys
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

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.34)
add_headline(fig, "Near lossless oracle, negligible overhead")

ax = axes[0]
style_axes(ax, "A  Oracle gap, hatched is estimate", ylabel="Median seconds")
xs = np.arange(3); w = 0.62
vals = [med_lo, med_adp, med_any]
cols = [GRAY_MID, ACCENT, GRAY_DARK]
labels = ["lossless EST", "adaptive", "any EST"]
bars = ax.bar(xs, vals, width=w, color=cols, zorder=3)
bars[0].set_hatch("///"); bars[2].set_hatch("///")
for b in (bars[0], bars[2]):
    b.set_edgecolor(BG)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=11.5)
ax.set_ylim(0, max(vals) * 1.25)

ax = axes[1]
style_axes(ax, "B  Controller overhead per decision call", ylabel="")
p95_ms = c4["decision_p95_s"] * 1e3
ax.barh([1], [5.0], height=0.35, color=GRAY_LIGHT, zorder=2)
ax.barh([1], [p95_ms], height=0.35, color=CHARCOAL, zorder=3)
leader(ax, (p95_ms, 1), "decision", (p95_ms + 0.15, 1.28), color=CHARCOAL, fontsize=12)
leader(ax, (5.0, 1), "limit", (5.15, 0.72), color=GRAY_DARK, fontsize=12)
ax.set_yticks([]); ax.set_xlim(0, 7.6); ax.set_ylim(0.3, 1.9)
ax.set_xlabel("Decision compute per budget-enforcement call (ms)", fontsize=11.5)

fig.savefig("research/figures/final/premium/fig12_oracle_overhead.png")
plt.close(fig)
print("saved fig12 frontier", med_adp / med_lo, med_adp / med_any)
