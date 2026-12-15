"""Fig 7 FRONTIER — SSD access patterns (Exp E). Data identical to
fig07_ssd_patterns.py (load_expe); rendering only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import matplotlib.ticker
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
df, summ = data.load_expe()

TIERS = {"warm": ("Warm", CHARCOAL, "-"), "direct": ("Direct", GRAY_DARK, "--"),
         "coldish": ("Cold-ish", GRAY_MID, ":")}
SIZES = [16, 64, 256]

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Storage layout shapes SSD throughput")


def mbps(ax, layout, title):
    for tier, (lab, c, ls) in TIERS.items():
        ys = []
        for sz in SIZES:
            r = df[(df.tier == tier) & (df.layout == layout) & (df.block_tok_equiv == sz) & (df.access == "sequential")]
            ys.append(float(r.effective_mbps.iloc[0]))
        ax.plot(SIZES, ys, ls, color=c, marker="o", markersize=7, linewidth=2.2, zorder=3)
        yoff = {"Warm": 220, "Direct": -220, "Cold-ish": 20}[lab]
        leader(ax, (SIZES[-1], ys[-1]), lab, (290, ys[-1] + yoff), color=c, fontsize=12)
    ax.set_xscale("log", base=2)
    ax.set_xticks(SIZES); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.set_xlim(13, 900)
    ax.set_xlabel("Block size (tokens)", fontsize=11.5)
    style_axes(ax, title, ylabel="MB/s")


mbps(axes[0, 0], "single", "A  Single-file layout")
mbps(axes[0, 1], "perblock", "B  File-per-block layout")

ax = axes[1, 0]
style_axes(ax, "C  p95 latency, single-file", ylabel="p95 latency (ms)")
for tier, (lab, c, ls) in TIERS.items():
    ys = []
    for sz in SIZES:
        r = df[(df.tier == tier) & (df.layout == "single") & (df.block_tok_equiv == sz) & (df.access == "sequential")]
        ys.append(float(r.p95_ms.iloc[0]))
    ax.plot(SIZES, ys, ls, color=c, marker="o", markersize=7, linewidth=2.2, zorder=3)
    yoff = {"Warm": -0.85, "Direct": 0.1, "Cold-ish": 0.95}[lab]
    leader(ax, (SIZES[-1], ys[-1]), lab, (290, ys[-1] + yoff), color=c, fontsize=12)
ax.set_xscale("log", base=2)
ax.set_xticks(SIZES); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
ax.set_xlim(13, 900)
ax.set_xlabel("Block size (tokens)", fontsize=11.5)

ax = axes[1, 1]
style_axes(ax, "D  Access order at 64 tokens", ylabel="Effective MB/s (64-token blocks)")
rows64 = df[df.block_tok_equiv == 64]
groups = sorted(rows64.groupby(["tier", "layout"]), key=lambda kv: (kv[0][0], kv[0][1]))
tier_col = {"warm": CHARCOAL, "direct": GRAY_DARK, "coldish": GRAY_MID}
for i, ((tier, layout), g) in enumerate(groups):
    seq = float(g[g.access == "sequential"].effective_mbps.iloc[0])
    rnd = float(g[g.access == "random"].effective_mbps.iloc[0])
    ax.bar(i - 0.2, seq, width=0.4, color=tier_col[tier], zorder=3)
    ax.bar(i + 0.2, rnd, width=0.4, color=tier_col[tier], alpha=0.45, edgecolor=tier_col[tier], linewidth=0.8, zorder=3)
ax.text(-0.55, 3520, "sequential", fontsize=11, color=CHARCOAL, zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.text(1.15, 3520, "random", fontsize=11, color=GRAY_MID, zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.set_xticks(range(len(groups)))
ax.set_xticklabels(["cold pb", "cold si", "direct pb", "direct si", "warm pb", "warm si"], fontsize=10.5)
ax.set_ylim(0, 3850)

fig.savefig("research/figures/final/premium/fig07_ssd_patterns.png")
plt.close(fig)
print("saved fig07 frontier")
