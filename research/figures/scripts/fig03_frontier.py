"""Fig 3 FRONTIER — controller behaviour. Data identical to fig03_controller.py
(decisions v2, Exp B series, Exp J via mosaicfig.data); rendering only."""
from __future__ import annotations
import json, sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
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
dec = data.load_decisions("v2")
B, _ = data.load_expB()
series = json.loads((data.RESULTS / "exp_B_20261212_183432_series.json").read_text())
data._record(data.RESULTS / "exp_B_20261212_183432_series.json", {})
J = data.load_expj()

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Controller chooses SSD, tracks pressure")

# A: predicted costs (log)
ax = axes[0, 0]
style_axes(ax, "A  Predicted costs, all alternatives", ylabel="Median predicted cost (log)")
cols = [("alt_ram_s", "Retain", GRAY_MID), ("alt_ssd_s", "SSD", CHARCOAL),
        ("alt_decomp_s", "Decompress", GRAY_DARK), ("alt_recompute_s", "Recompute", GRAY_LIGHT)]
for i, (c, lab, col) in enumerate(cols):
    v_us = float(np.median(dec[c])) * 1e6
    ax.bar(i, v_us, color=col, width=0.58, zorder=3)
ax.set_yscale("log"); ax.set_ylim(1, 4e5)
ax.set_xticks(range(4)); ax.set_xticklabels([c[1] for c in cols], fontsize=11)

# B: Exp B phase walls
ax = axes[0, 1]
style_axes(ax, "B  Pressure-step response", ylabel="Wall time (s, median)")
pols = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
labs = ["RAM only", "adaptive", "static SSD", "INT8", "static Zlib"]
c1 = [float(np.median(B[B.policy == p].phase1_wall_s)) for p in pols]
c2 = [float(np.median(B[B.policy == p].phase2_wall_s)) for p in pols]
x = np.arange(len(pols))
ax.bar(x, c1, color=GRAY_MID, width=0.58, zorder=3)
ax.bar(x, c2, bottom=c1, color=CHARCOAL, width=0.58, zorder=3)
imax = int(np.argmax([a + b for a, b in zip(c1, c2)]))
leader(ax, (imax + 0.29, c1[imax] / 2), "phase 1", (imax + 0.55, c1[imax] / 2), color=INK, fontsize=11)
leader(ax, (imax + 0.29, c1[imax] + c2[imax] / 2), "phase 2", (imax + 0.55, c1[imax] + c2[imax] / 2), color=INK, fontsize=11)
ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=11)
ax.set_xlim(-0.6, imax + 1.7)
ax.set_ylim(0, 68)

# C: accounted trajectory (adaptive = accent hero line)
ax = axes[1, 0]
style_axes(ax, "C  Accounted trajectory", ylabel="Accounted RAM (MB)")
row = [r for r in series if r["policy"] == "adaptive" and r["rep"] == 0][0]
acc = np.array(row["accounted_samples"], dtype=float) / 1e6
gen_pos = np.arange(len(acc)) - 512
req_mb = (512 + 128) * 46080 / 1e6
ax.plot(gen_pos, acc, color=ACCENT, linewidth=2.2, zorder=3)
ax.axhline(req_mb, color=GRAY_DARK, linestyle=":", linewidth=1.4, zorder=2)
ax.axhline(req_mb * 0.25, color=GRAY_MID, linestyle="--", linewidth=1.4, zorder=2)
ax.axvline(64, color=GRAY_DARK, linestyle=":", linewidth=1.2, zorder=2)
ax.text(30, 25.5, "adaptive", fontsize=12, color=ACCENT, zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.text(132, req_mb + 0.8, "full budget", fontsize=11.5, color=GRAY_DARK, ha="right", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.text(132, req_mb * 0.25 + 0.8, "quarter budget", fontsize=11.5, color=GRAY_MID, ha="right", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.set_xlim(-20, 140); ax.set_ylim(0, 32)
ax.set_xlabel("Generation token", fontsize=11.5)

# D: held-out calibration (name-only cluster leaders, data-coord anchors)
ax = axes[1, 1]
style_axes(ax, "D  Held-out calibration", ylabel="Measured held-out (s)")
opstyle = {"ssd": (CHARCOAL, "o"), "int8": (GRAY_DARK, "P"), "fp16": (GRAY_MID, "v"),
           "zlib": (GRAY_DARK, "D"), "recompute": (GRAY_MID, "x")}
anchors = {"int8": (0.0018, 0.0032), "fp16": (0.045, 0.006), "ssd": (0.055, 0.16),
           "zlib": (0.17, 0.55), "recompute": (2.2, 3.2)}
for op, (c, mk) in opstyle.items():
    cells = [h for h in J["heldout_cells"] if h["op"] == op]
    ax.scatter([h["pred_s"] for h in cells], [h["actual_s"] for h in cells],
               color=c, marker=mk, s=120, edgecolors="white", linewidths=0.6, zorder=3)
    mx = float(np.median([h["pred_s"] for h in cells])); my = float(np.median([h["actual_s"] for h in cells]))
    leader(ax, (mx, my), op, anchors[op], color=c, fontsize=12)
lims = [1e-3, 1e2]
ax.plot(lims, lims, color=GRAY_MID, linestyle="--", linewidth=1.1, zorder=2)
ax.text(0.97, 0.05, "parity", transform=ax.transAxes, fontsize=11.5, color=GRAY_DARK, ha="right", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(lims); ax.set_ylim(8e-4, 1.4e2)
ax.set_xlabel("Predicted (frozen model, s)", fontsize=11.5)

fig.savefig("research/figures/final/premium/fig03_controller_behaviour.png")
plt.close(fig)
print("saved fig03 frontier")
