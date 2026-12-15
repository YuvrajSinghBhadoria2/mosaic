"""Fig 5 FRONTIER — retrieval vs recomputation. Data identical to
fig05_recompute_vs_ssd.py (exp_g2_20261212_213540.csv); rendering only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mosaicfig import data
from premium_style import (BG, INK, SUB, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK,
                           CHARCOAL, apply_frontier_style, style_axes, add_headline)


def leader(ax, xy, text, xytext, color=INK, fontsize=11.5, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
data.reset_provenance()
G2P = data.RESULTS / "exp_g2_20261212_213540.csv"
g2 = pd.read_csv(G2P)
data._record(G2P, {"rows": len(g2)})
assert set(g2.prefix_len.unique()) == {64, 128, 256, 512, 1024, 2048}

fig, axes = plt.subplots(1, 3, figsize=(14.0, 6.4), gridspec_kw={"width_ratios": [1.3, 1.0, 1.0]})
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.32)
add_headline(fig, "Replay never beats SSD restore")


def series(method):
    sub = g2[g2.method == method].sort_values("prefix_len")
    return sub.prefix_len.to_numpy(), sub.restore_s_median.to_numpy(float)


ax = axes[0]
style_axes(ax, "A  Retrieval restore times", ylabel="Restore time (s)")
for method, c, mk, lab, ls in [
        ("ssd_warm", CHARCOAL, "o", "SSD restore", "-"),
        ("ssd_direct", GRAY_MID, "s", "SSD direct", "--"),
        ("int8_ram", GRAY_DARK, "P", "INT8 dequant", "--"),
        ("fp16_ram", GRAY_LIGHT, "v", "FP16 dequant", "--")]:
    L, v = series(method)
    ax.plot(L, v, ls, color=c, marker=mk, markersize=7, linewidth=2.2, zorder=3)
    yoff = {"SSD restore": 0.72, "SSD direct": 1.45, "INT8 dequant": 1.0, "FP16 dequant": 1.0}[lab]
    leader(ax, (L[-1], v[-1]), lab, (2250, v[-1] * yoff), color=INK, fontsize=11.5)
ax.set_yscale("log"); ax.set_xlim(50, 5200); ax.set_ylim(0.0015, 3)
ax.set_xlabel("Prefix length L (tokens)", fontsize=11.5)

ax = axes[1]
style_axes(ax, "B  Recompute replay times", ylabel="Replay time (s)")
L, v = series("recompute")
ax.plot(L, v, ":x", color=GRAY_DARK, marker="x", markersize=9, linewidth=2.2, zorder=3)
leader(ax, (L[2], v[2]), "replay", (700, v[2] * 0.42), color=GRAY_DARK, fontsize=11.5)
ax.set_xlabel("Prefix length L (tokens)", fontsize=11.5)
ax.set_ylim(0, 72)

ax = axes[2]
style_axes(ax, "C  Replay-to-SSD ratio", ylabel="Replay / SSD-restore ratio")
_, ssd = series("ssd_warm")
ratios = v / ssd
ax.bar(range(len(L)), ratios, color=CHARCOAL, width=0.58, zorder=3)
ax.set_xticks(range(len(L))); ax.set_xticklabels([str(int(x)) for x in L], fontsize=10.5)
ax.set_xlabel("Prefix length L (tokens)", fontsize=11.5)
ax.set_ylim(0, 210)

fig.savefig("research/figures/final/premium/fig05_recompute_vs_ssd.png")
plt.close(fig)
print("saved fig05 frontier")
