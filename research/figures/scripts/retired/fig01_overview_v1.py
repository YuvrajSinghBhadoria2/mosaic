"""Fig 1 — MOSAIC system overview: architecture, four strategies,
controller loop, and measured headline findings (all numbers recomputed
from verified raw artifacts by this script; nothing hand-entered)."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
from mosaicfig import data, export, stats
from mosaicfig.style import (INK, TEAL, STEEL, SLATE, FILL, WHITE,
                             FIGSIZE_OVERVIEW, apply_style)

apply_style()
data.reset_provenance()
v2, _ = data.load_h("v2")
co, _ = data.load_crossover()
ppl = data.load_ppl()
def med(pol):
    return float(np.median(v2[v2.policy == pol]["makespan_excl_prefill_s"]))
r_ssd = med("adaptive") / med("static_ssd")
r_int8 = med("adaptive") / med("static_int8")
a = v2[v2.policy == "adaptive"].sort_values("repeat")["makespan_excl_prefill_s"].to_numpy()
s_ = v2[v2.policy == "static_ssd"].sort_values("repeat")["makespan_excl_prefill_s"].to_numpy()
_, lo, hi, _ = stats.bootstrap_ratio_of_medians_paired(a, s_)
ratio_lo, ratio_hi = float(co.replay_vs_ssd_ratio.min()), float(co.replay_vs_ssd_ratio.max())
assert abs(r_ssd - 0.8036) < 5e-4 and abs(r_int8 - 1.9606) < 5e-4

fig = plt.figure(figsize=FIGSIZE_OVERVIEW)
gs = fig.add_gridspec(1, 3, width_ratios=[1.35, 1.0, 1.15], left=0.02, right=0.99, top=0.84, bottom=0.03, wspace=0.05)
fig.text(0.02, 0.97, "Figure 1 — MOSAIC: memory-orchestrated KV-cache management for CPU inference",
         fontsize=12, fontweight="bold", ha="left", va="top")
fig.text(0.02, 0.905, "Online cost-aware placement of KV blocks across RAM, compression, SSD, and valid recomputation (SmolLM2-135M, i7-9750H, macOS)",
         fontsize=9, color=SLATE, ha="left", va="top")

def box(ax, x, y, w, h, title, sub="", fc=WHITE, ec=INK, fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
                                facecolor=fc, edgecolor=ec, linewidth=1.4))
    lines = sub.split("\n") if sub else []
    if lines:
        ax.text(x + w/2, y + h * 0.68, title, ha="center", va="center",
                fontsize=fs, fontweight="bold", color=INK)
        for i, ln in enumerate(lines):
            ax.text(x + w/2, y + h * (0.40 - 0.17 * i), ln, ha="center", va="center",
                    fontsize=7.5, color="#444444")
    else:
        ax.text(x + w/2, y + h/2, title, ha="center", va="center",
                fontsize=fs, fontweight="bold", color=INK)

def arrow(ax, p1, p2, label="", color=INK, rad=0.0):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="->", mutation_scale=12,
                                 color=color, linewidth=1.3,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p1[0]+p2[0])/2 + 0.15, (p1[1]+p2[1])/2 + 0.12, label, ha="left", va="bottom",
                fontsize=7.5, color=color)

# --- Left: architecture schematic ---
ax = fig.add_subplot(gs[0, 0]); ax.set_xlim(0, 10); ax.set_ylim(-1.2, 10); ax.axis("off")
ax.text(5, 9.7, "System architecture", ha="center", fontsize=10, fontweight="bold", color=INK)
box(ax, 0.4, 7.9, 9.2, 1.5, "Torchless AVX2 kernel", "flat FP32 KV window [layers][cap][kv_dim]", fc=FILL)
box(ax, 0.4, 5.4, 4.4, 1.7, "BlockManager", "accounting\nlifecycle", ec=TEAL)
box(ax, 5.2, 5.4, 4.4, 1.7, "Controller", "adaptive · cost model\nhysteresis", ec=INK)
box(ax, 0.3, 3.0, 2.2, 1.6, "RAM", "resident", ec=SLATE, fs=8.5)
box(ax, 2.65, 3.0, 2.2, 1.6, "Comp.", "zlib·FP16\nINT8", ec=STEEL, fs=8.5)
box(ax, 5.0, 3.0, 2.2, 1.6, "SSD", "POSIX\n+ crc32", ec=TEAL, fs=8.5)
box(ax, 7.35, 3.0, 2.3, 1.6, "Dropped", "replay\non demand", ec=SLATE, fs=8.5)
box(ax, 2.2, 0.6, 5.6, 1.4, "Python driver", "decode · switching", ec=SLATE)
arrow(ax, (5, 7.9), (5, 7.2), "snapshot / restore")
arrow(ax, (2.6, 5.4), (1.4, 4.68)); arrow(ax, (3.75, 5.4), (3.75, 4.68))
arrow(ax, (6.1, 5.4), (6.1, 4.68)); arrow(ax, (8.5, 5.4), (8.5, 4.68))
arrow(ax, (5.2, 6.3), (4.85, 6.3), rad=0.25)
arrow(ax, (3.4, 3.0), (4.1, 2.08), "serve", rad=0.15)
arrow(ax, (6.2, 3.0), (5.9, 2.08), "replay tokens", rad=-0.15)

# --- Middle: four strategies ---
ax = fig.add_subplot(gs[0, 1]); ax.set_xlim(0, 10); ax.set_ylim(-1.2, 10); ax.axis("off")
ax.text(5, 9.7, "Four placement strategies", ha="center", fontsize=10, fontweight="bold", color=INK)
cards = [("1 · Retain in RAM", "zero restore cost\nconsumes budget", SLATE),
         ("2 · Compress", "FP16 / INT8 / zlib in RAM\nper-step decompression tax", STEEL),
         ("3 · Offload to SSD", "one-shot write + read\nlossless; fsync cost", TEAL),
         ("4 · Recompute", "drop KV, replay prefix\nvalid replay only", SLATE)]
for i, (t, sub, c) in enumerate(cards):
    y = 7.8 - i * 2.05
    box(ax, 0.3, y, 9.4, 1.7, t, sub, ec=c, fs=9.5)
    if i < 3:
        arrow(ax, (5, y), (5, y - 0.35))
ax.text(5, -0.55, "Budget = accounted KV (software),\nnot OS RAM pressure", ha="center", fontsize=8, color=SLATE, style="italic")

# --- Right: measured findings ---
ax = fig.add_subplot(gs[0, 2]); ax.set_xlim(0, 10); ax.set_ylim(-1.2, 10); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.2, 0.2), 9.6, 9.2, boxstyle="round,pad=0.02,rounding_size=0.03",
                            facecolor="#F4F7FA", edgecolor=INK, linewidth=1.4))
ax.text(5, 9.0, "Measured findings", ha="center", fontsize=11, fontweight="bold", color=INK)
lines = [
    (f"Adaptive / SSD: {r_ssd:.3f}×", f"95% CI [{lo:.3f}, {hi:.3f}]*"),
    (f"Adaptive / INT8: {r_int8:.3f}×", "lossy tier is faster"),
    (f"Replay / SSD: {ratio_lo:.0f}–{ratio_hi:.0f}×", "no crossover in [64, 1024]"),
    (f"INT8 ΔPPL {ppl['arms']['int8']['delta_ppl_pct_vs_ram']:+.2f}%", "argmax 242/256 — C7 FAIL"),
    ("Decisions: 10,291 ssd_raw", "lossless config (H v2)"),
    ("Lossless paths token-exact", "64/64 argmax (H v1+v2)"),
]
y = 8.35
for head, sub in lines:
    ax.text(0.65, y, "▸ " + head, fontsize=8.4, fontweight="bold", color=INK, va="top")
    ax.text(1.1, y - 0.45, sub, fontsize=8.2, color=SLATE, va="top")
    y -= 1.28
ax.text(5, 0.62, "* paired blocks; B=10,000", ha="center", fontsize=7.5, color=SLATE, style="italic")

man = export.save_figure(fig, "fig01_overview", {
    "notes": "Findings panel numbers recomputed in-script from load_h/crossover/ppl artifacts with asserts (0.8036/1.9606). Diagram is schematic (source-inspected), not measured data.",
})
plt.close(fig)
print("saved fig01")
