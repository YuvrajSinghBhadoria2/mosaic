"""Fig 4 — Compression & quality, paper style v2.
Lossless (zlib/SSD) exactness controls alongside lossy INT8/FP16.
C7 verdict annotated from measured values. Rendering only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, AMBER, AMBER_LT, STEEL, VERMILION, SLATE,
                             FIGSIZE_DOUBLE_TALL, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
ppl = data.load_ppl()
co, _ = data.load_crossover()

arms = ["ram", "int8", "fp16", "zlib", "ssd"]
labels = {"ram": "RAM", "int8": "INT8", "fp16": "FP16", "zlib": "zlib", "ssd": "SSD raw"}
colors = {"ram": SLATE, "int8": AMBER, "fp16": AMBER_LT, "zlib": STEEL, "ssd": TEAL}

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.10, right=0.98, top=0.94, bottom=0.10, hspace=0.62, wspace=0.26)

ax = axes[0, 0]; paper_ax(ax, ygrid=True)
vals = [ppl["arms"][a]["delta_ppl_pct_vs_ram"] for a in arms]
ax.bar(range(len(arms)), vals, color=[colors[a] for a in arms], width=0.58)
ax.axhline(2.0, color=VERMILION, linestyle="--", linewidth=1.4)
ax.text(4.35, 2.1, "C7 limit +2.0%", fontsize=11, color=VERMILION, ha="right")
ax.axhline(0, color=INK, linewidth=0.9)
for i, v in enumerate(vals):
    ax.text(i, v + 0.07, f"{v:+.3f}%", ha="center", fontsize=11)
ax.set_xticks(range(len(arms))); ax.set_xticklabels([labels[a] for a in arms], fontsize=10.5)
ax.set_ylabel("ΔPPL vs RAM (%)")
ax.set_ylim(-0.15, 2.6)
panel_head(ax, "A", "Perplexity delta")

ax = axes[0, 1]; paper_ax(ax, ygrid=True)
agree = [ppl["arms"][a]["argmax_match_span_vs_ram"] / 256 * 100 for a in arms]
ax.scatter(range(len(arms)), agree, s=150, color=[colors[a] for a in arms],
           edgecolors="white", linewidths=0.9, zorder=3)
ax.axhline(98.0, color=VERMILION, linestyle="--", linewidth=1.4)
ax.text(4.35, 98.5, "C7 limit 98%", fontsize=11, color=VERMILION, ha="right")
for i, v in enumerate(agree):
    off = -1.6 if v < 99 else 0.7
    ax.text(i, v + off, f"{v:.1f}%", ha="center", fontsize=11)
ax.set_xticks(range(len(arms))); ax.set_xticklabels([labels[a] for a in arms], fontsize=10.5)
ax.set_ylabel("Argmax agreement with RAM (%)")
ax.set_ylim(90, 102.5)
panel_head(ax, "B", "Token agreement vs RAM")

ax = axes[1, 0]; paper_ax(ax, ygrid=True)
r1024 = co[co.prefix_len == 1024].iloc[0]
items = [("INT8 dequant", float(r1024.int8_restore_s_median), AMBER),
         ("FP16 dequant", float(r1024.fp16_restore_s_median), AMBER_LT),
         ("SSD restore", float(r1024.ssd_restore_s_median), TEAL),
         ("zlib decomp.", float(r1024.zlib_restore_s_median), STEEL),
         ("replay", float(r1024.replay_s_median), SLATE)]
y = np.arange(len(items))[::-1]
for yi, (lab, v, c) in zip(y, items):
    ax.barh(yi, v, color=c, height=0.55)
    ax.text(v * 1.18, yi, f"{v:.3f}s" if v < 1 else f"{v:.1f}s", va="center", fontsize=11)
ax.set_yticks(y); ax.set_yticklabels([i[0] for i in items], fontsize=11)
ax.set_xscale("log"); ax.set_xlim(0.015, 90)
ax.tick_params(axis="x", which="minor", left=False)
ax.set_xlabel("Restore time at L=1024 (s)")
panel_head(ax, "C", "Restore cost by tier (Exp G)")

ax = axes[1, 1]; paper_ax(ax, ygrid=True)
pts = [("INT8", ppl["arms"]["int8"]["delta_ppl_pct_vs_ram"], float(r1024.int8_restore_s_median), AMBER, "P"),
       ("FP16", ppl["arms"]["fp16"]["delta_ppl_pct_vs_ram"], float(r1024.fp16_restore_s_median), AMBER_LT, "v"),
       ("zlib", ppl["arms"]["zlib"]["delta_ppl_pct_vs_ram"], float(r1024.zlib_restore_s_median), STEEL, "D"),
       ("SSD raw", ppl["arms"]["ssd"]["delta_ppl_pct_vs_ram"], float(r1024.ssd_restore_s_median), TEAL, "^")]
offsets = {"INT8": (8, 4), "FP16": (8, 4), "zlib": (10, 2), "SSD raw": (10, -16)}
for lab, dp, rt, c, mk in pts:
    ax.scatter([dp], [rt], s=110, color=c, marker=mk, edgecolors="white", linewidths=0.8, zorder=3)
    ax.annotate(lab, (dp, rt), textcoords="offset points", xytext=offsets[lab], fontsize=10)
ax.set_xlim(-0.04, 0.65)
ax.set_yscale("log")
ax.set_xlabel("ΔPPL vs RAM (%)")
ax.set_ylabel("Restore time L=1024 (s)")
ax.axvline(0, color=INK, linewidth=0.9, linestyle="--")
panel_head(ax, "D", "Quality vs cost")

man = export.save_figure(fig, "fig04_compression_quality", {
    "notes": "PPL arms from exp_f_ppl_20261212_175541.json (section 4.3 method, deterministic rerun-verified). Size ratios by construction: INT8 ~0.25x, FP16 0.5x (unit-tested); zlib ~0.93x measured by baseline_check rerun (FINAL_RESEARCH_AUDIT) - not plotted as a measured bar here. Paper-style v2 rendering.",
    "C7_verdict": "FAIL (dPPL leg pass +0.171%<=2%; argmax-vs-RAM leg 242/256=94.5%<98%)",
    "data_availability": "DATA AVAILABLE (PPL + crossover complete); Panel B uses points on labeled truncated axis 90-102",
})
plt.close(fig)
print("saved fig04")
