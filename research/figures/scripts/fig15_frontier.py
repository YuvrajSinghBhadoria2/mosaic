"""Fig 15 FRONTIER — demotion policy comparison (trace replay).
Data identical to fig15_policies.py (exp_policies latest by mtime); rendering only."""
from __future__ import annotations
import glob, json, pathlib, sys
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
p = pathlib.Path(sorted(glob.glob("benchmarks/results/exp_policies_*.json"), key=lambda x: pathlib.Path(x).stat().st_mtime)[-1])
data._record(p.resolve())
print(f"source: {p}")
d = json.loads(p.read_text())
pol = d["policies"]
order = ["static_oldest", "lru", "lfu", "cost_adaptive", "oracle"]
labels = ["static oldest", "LRU", "LFU", "cost-adaptive", "oracle"]
cols = [GRAY_MID, GRAY_DARK, GRAY_MID, ACCENT, CHARCOAL]
for o in order:
    print(f"{o:16s} wasted={pol[o]['wasted']} precision={pol[o]['precision']:.3f} recall={pol[o]['recall']:.3f}")

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.30)
add_headline(fig, "Cost-aware demotion wastes fewest blocks")

ax = axes[0]
style_axes(ax, "A  Wasted demotions by policy", ylabel="Wasted demotions (blocks)")
xs = np.arange(len(order))
ax.bar(xs, [pol[o]["wasted"] for o in order], width=0.58, color=cols, zorder=3)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=11)
ax.set_ylim(0, max(pol[o]["wasted"] for o in order) * 1.18)

ax = axes[1]
style_axes(ax, "B  Demotion precision and recall", ylabel="Precision / recall vs cold set")
prec = [pol[o]["precision"] for o in order]; rec = [pol[o]["recall"] for o in order]
b = 0.36
ax.bar(xs - b / 2, prec, width=b, color=CHARCOAL, zorder=3)
ax.bar(xs + b / 2, rec, width=b, color=GRAY_MID, zorder=3)
# direct phase-style labels flanking the first group's bars (no legend box)
leader(ax, (xs[0] - b / 2, prec[0]), "precision", (xs[0] - b / 2 - 0.06, prec[0] + 0.10),
       color=CHARCOAL, fontsize=11.5, ha="right")
leader(ax, (xs[0] + b / 2, rec[0]), "recall", (xs[0] + b / 2 + 0.06, rec[0] + 0.10),
       color=GRAY_DARK, fontsize=11.5, ha="left")
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=11)
ax.set_ylim(0, 1.18)
ax.set_xlim(-0.85, len(order) - 0.15)

fig.savefig("research/figures/final/premium/fig15_policies.png")
plt.close(fig)
print("saved fig15 frontier")
