"""Fig 4 FRONTIER — compression & quality. Data identical to
fig04_compression_quality.py (load_ppl + load_crossover); rendering only."""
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
ppl = data.load_ppl()
co, _ = data.load_crossover()

arms = ["ram", "int8", "fp16", "zlib", "ssd"]
labels = {"ram": "RAM only", "int8": "INT8", "fp16": "FP16", "zlib": "static Zlib", "ssd": "static SSD"}
colors = {"ram": GRAY_MID, "int8": GRAY_DARK, "fp16": GRAY_LIGHT, "zlib": CHARCOAL, "ssd": SUB}

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Lossy compression fails transparency gate")

ax = axes[0, 0]
style_axes(ax, "A  Perplexity change vs RAM", ylabel="ΔPPL vs RAM (%)")
vals = [ppl["arms"][a]["delta_ppl_pct_vs_ram"] for a in arms]
ax.bar(range(len(arms)), vals, color=[colors[a] for a in arms], width=0.58, zorder=3)
ax.axhline(2.0, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=4)
ax.axhline(0, color=INK, linewidth=0.9, zorder=4)
ax.set_xticks(range(len(arms))); ax.set_xticklabels([labels[a] for a in arms], fontsize=11)
ax.set_ylim(-0.15, 2.6)

ax = axes[0, 1]
style_axes(ax, "B  Token agreement vs RAM", ylabel="Agreement with RAM (%)")
agree = [ppl["arms"][a]["argmax_match_span_vs_ram"] / 256 * 100 for a in arms]
ax.scatter(range(len(arms)), agree, s=170, color=[colors[a] for a in arms],
           edgecolors="white", linewidths=0.9, zorder=3)
ax.axhline(98.0, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=4)
ax.set_xticks(range(len(arms))); ax.set_xticklabels([labels[a] for a in arms], fontsize=11)
ax.set_ylim(90, 102.5)

ax = axes[1, 0]
style_axes(ax, "C  Restore cost by tier", ylabel="")
r1024 = co[co.prefix_len == 1024].iloc[0]
items = [("INT8", float(r1024.int8_restore_s_median), GRAY_DARK),
         ("FP16", float(r1024.fp16_restore_s_median), GRAY_LIGHT),
         ("SSD", float(r1024.ssd_restore_s_median), CHARCOAL),
         ("zlib", float(r1024.zlib_restore_s_median), GRAY_MID),
         ("replay", float(r1024.replay_s_median), SUB)]
y = np.arange(len(items))[::-1]
for yi, (lab, v, c) in zip(y, items):
    ax.barh(yi, v, color=c, height=0.55, zorder=3)
ax.set_yticks(y); ax.set_yticklabels([i[0] for i in items], fontsize=11.5)
ax.set_xscale("log"); ax.set_xlim(0.015, 90)
ax.tick_params(axis="x", which="minor", left=False)
ax.set_xlabel("Restore time at L=1024 (s)", fontsize=11.5)

ax = axes[1, 1]
style_axes(ax, "D  Quality vs cost", ylabel="Restore time L=1024 (s)")
pts = [("INT8", ppl["arms"]["int8"]["delta_ppl_pct_vs_ram"], float(r1024.int8_restore_s_median), GRAY_DARK, "P"),
       ("FP16", ppl["arms"]["fp16"]["delta_ppl_pct_vs_ram"], float(r1024.fp16_restore_s_median), GRAY_LIGHT, "v"),
       ("zlib", ppl["arms"]["zlib"]["delta_ppl_pct_vs_ram"], float(r1024.zlib_restore_s_median), GRAY_MID, "D"),
       ("SSD", ppl["arms"]["ssd"]["delta_ppl_pct_vs_ram"], float(r1024.ssd_restore_s_median), CHARCOAL, "^")]
for lab, dp, rt, c, mk in pts:
    ax.scatter([dp], [rt], s=130, color=c, marker=mk, edgecolors="white", linewidths=0.8, zorder=3)
anchors = {"INT8": (0.21, 0.017), "FP16": (0.545, 0.095), "zlib": (0.16, 0.20), "SSD": (0.30, 0.55)}
for lab, dp, rt, c, mk in pts:
    leader(ax, (dp, rt), lab, anchors[lab], color=INK if lab != "INT8" else INK, fontsize=12)
ax.set_xlim(-0.04, 0.68)
ax.set_ylim(0.004, 2.2)
ax.set_yscale("log")
ax.set_xlabel("ΔPPL vs RAM (%)", fontsize=11.5)
ax.axvline(0, color=INK, linewidth=0.9, linestyle="--", zorder=2)

fig.savefig("research/figures/final/premium/fig04_compression_quality.png")
plt.close(fig)
print("saved fig04 frontier")
