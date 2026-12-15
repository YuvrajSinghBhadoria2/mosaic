"""Fig 2 FRONTIER — Exp H workload shift. Data identical to fig02_h_workload.py
(mosaicfig.data.load_h v1/v2); frontier editorial rendering only.
Output: research/figures/final/premium/fig02_h_workload_shift.png"""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data
from premium_style import (BG, INK, SUB, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK,
                           CHARCOAL, apply_frontier_style, style_axes, add_headline,
                           draw_clean_bars, draw_stacked_bars)

PALE = "#ECE8DF"


def leader(ax, xy, text, xytext, color=INK, fontsize=11, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
data.reset_provenance()
v2, _ = data.load_h("v2")
v1, _ = data.load_h("v1")
ORDER = ["ram_only", "static_int8", "static_fp16", "adaptive", "static_ssd", "static_zlib", "static_recompute"]
LABELS = {"ram_only": "RAM only", "static_int8": "INT8", "static_fp16": "FP16", "adaptive": "adaptive",
          "static_ssd": "static SSD", "static_zlib": "static Zlib", "static_recompute": "recompute"}
COLORS = {"ram_only": GRAY_MID, "static_int8": GRAY_DARK, "static_fp16": GRAY_LIGHT, "adaptive": ACCENT,
          "static_ssd": CHARCOAL, "static_zlib": GRAY_DARK, "static_recompute": GRAY_MID}
MARKERS = {"ram_only": "o", "static_int8": "P", "static_fp16": "v", "adaptive": "*",
           "static_ssd": "s", "static_zlib": "D", "static_recompute": "X"}

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Adaptive wins under workload shift")

# A: distributions — points + median ticks, log scale
ax = axes[0, 0]
style_axes(ax, "A  Makespan by policy", ylabel="Makespan excl. prefill (s)")
for i, pol in enumerate(ORDER):
    vals = np.sort(v2[v2.policy == pol]["makespan_excl_prefill_s"].to_numpy())
    med = float(np.median(vals))
    offs = np.linspace(-0.14, 0.14, len(vals))
    ax.scatter(i + offs, vals, s=90, color=COLORS[pol], marker=MARKERS[pol], zorder=3,
               linewidths=0.7, edgecolors=CHARCOAL if pol == "static_fp16" else "none")
    ax.plot([i - 0.3, i + 0.3], [med, med], color=COLORS[pol], linewidth=3.2, zorder=3)
ax.set_yscale("log"); ax.set_ylim(0.9, 120)
ax.set_xticks(range(len(ORDER)))
ax.set_xticklabels([LABELS[p] for p in ORDER], fontsize=10.5)

# B: controller fix v1 vs v2 (hero v2 = accent)
ax = axes[0, 1]
style_axes(ax, "B  Controller fix, v1 to v2", ylabel="Median makespan excl. prefill (s)")
pols = ["adaptive", "static_ssd"]
x = np.arange(len(pols)); w = 0.34
xs_all, hs_all, cs_all = [], [], []
# Panel B colors: ACCENT only on adaptive v2; CHARCOAL on static SSD v2; GRAY_LIGHT on both v1
BARCOL = {"adaptive": (GRAY_LIGHT, ACCENT), "static_ssd": (GRAY_LIGHT, CHARCOAL)}
for j, (ver, df) in enumerate((("v1", v1), ("v2", v2))):
    meds = [float(np.median(df[df.policy == p]["makespan_excl_prefill_s"])) for p in pols]
    for xi, m, p in zip(x + (j - 0.5) * w, meds, pols):
        xs_all.append(xi); hs_all.append(m); cs_all.append(BARCOL[p][j])
        ax.text(xi, m + 0.14, ver, ha="center", fontsize=11, color=SUB, zorder=4,
                bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
for xi, m, c in zip(xs_all, hs_all, cs_all):
    ax.bar([xi], [m], width=w, color=c, zorder=3)
ax.set_xticks(x); ax.set_xticklabels(["adaptive", "static SSD"], fontsize=10.5)
ax.set_ylim(0, 5.6)

# C: switch-cost decomposition — stacked bars, right-side leaders on last bar
ax = axes[1, 0]
style_axes(ax, "C  Switch-cost breakdown", ylabel="Seconds (median)")
CORDER = ORDER[:-1]
comps = [("switch_snapshot_s", GRAY_LIGHT, "snapshot"),
         ("switch_place_s", GRAY_MID, "place"),
         ("switch_restore_s", CHARCOAL, "restore")]
series_list, cs, seg = [], [], {}
bottom = np.zeros(len(CORDER))
for col, c, lab in comps:
    vals = np.array([float(np.median(v2[v2.policy == p][col])) for p in CORDER])
    seg[lab] = (bottom.copy(), vals)
    series_list.append(vals); cs.append(c)
    bottom += vals
excl = np.array([float(np.median(v2[v2.policy == p]["makespan_excl_prefill_s"])) for p in CORDER])
rest = np.maximum(excl - bottom, 0)
seg["decode"] = (bottom.copy(), rest)
series_list.append(rest); cs.append(PALE)
draw_stacked_bars(ax, range(len(CORDER)), series_list, cs, width=0.58)
last = len(CORDER) - 1
for lab, (b0, vals) in seg.items():
    if vals[last] <= 0:
        continue
    leader(ax, (last + 0.29, b0[last] + vals[last] / 2), lab,
           (last + 0.55, b0[last] + vals[last] / 2), color=INK, fontsize=11)
ax.set_xticks(range(len(CORDER))); ax.set_xticklabels([LABELS[p] for p in CORDER], fontsize=10.5)
ax.set_xlim(-0.6, last + 1.9)

# D: footprint vs tight budget — dashed reference line
ax = axes[1, 1]
style_axes(ax, "D  Footprint vs tight budget", ylabel="Accounted RAM (MB)")
tight = 8073216
vals = [float(v2[v2.policy == p]["ram_used"].iloc[0]) / 1e6 for p in ORDER]
ax.bar(range(len(ORDER)), vals, width=0.58, color=[COLORS[p] for p in ORDER], zorder=3)
ax.axhline(tight / 1e6, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=4)
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels([LABELS[p] for p in ORDER], fontsize=10.5)
ax.set_ylim(0, 30)

fig.savefig("research/figures/final/premium/fig02_h_workload_shift.png")
plt.close(fig)
print("saved fig02 frontier")
