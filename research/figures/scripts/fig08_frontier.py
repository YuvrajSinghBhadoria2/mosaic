"""Fig 8 FRONTIER — stable budgets, pressure step, lengths (Exps A/B/C).
Data identical to fig08_pressure_lengths.py; rendering only."""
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
R = data.RESULTS
data.reset_provenance()
A = pd.read_csv(R / "exp_A_20261212_191845.csv"); data._record(R / "exp_A_20261212_191845.csv", {"rows": len(A)})
B = pd.read_csv(R / "exp_B_20261212_183432.csv"); data._record(R / "exp_B_20261212_183432.csv", {"rows": len(B)})
C128 = pd.read_csv(R / "exp_C_128_20261212_192155.csv"); data._record(R / "exp_C_128_20261212_192155.csv", {"rows": len(C128)})
C512 = pd.read_csv(R / "exp_C_512_20261212_193431.csv"); data._record(R / "exp_C_512_20261212_193431.csv", {"rows": len(C512)})
C2048 = pd.read_csv(R / "exp_C_2048_20261212_204258.csv"); data._record(R / "exp_C_2048_20261212_204258.csv", {"rows": len(C2048)})
assert (A.argmax_match.eq(128) | A.policy.isin(["static_int8", "static_fp16"])).all()

POLS = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib", "static_fp16"]
COLS = {"ram_only": GRAY_MID, "adaptive": ACCENT, "static_ssd": CHARCOAL, "static_int8": GRAY_DARK,
        "static_zlib": GRAY_DARK, "static_fp16": GRAY_LIGHT}
LABS = {"ram_only": "RAM only", "adaptive": "adaptive", "static_ssd": "static SSD",
        "static_int8": "INT8", "static_zlib": "static Zlib", "static_fp16": "FP16"}

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Tighter budgets slow every policy")

# A: Exp A wall by budget (bars = median)
ax = axes[0, 0]
style_axes(ax, "A  Stable budgets", ylabel="Wall time (s)")
budgets = [1.0, 0.5, 0.25]
x = np.arange(len(budgets))
for j, pol in enumerate(POLS):
    w = 0.13
    meds = [float(A[(A.policy == pol) & (A.budget_frac == bf)].wall_s.median()) for bf in budgets]
    ax.bar(x + (j - 2.5) * w, meds, width=w * 0.9, color=COLS[pol], zorder=3)
ax.set_xticks(x); ax.set_xticklabels(["100%", "50%", "25%"], fontsize=11.5)
for pol in POLS:
    v = float(A[(A.policy == pol) & (A.budget_frac == 0.25)].wall_s.median())
    absy = {"static_zlib": v, "static_ssd": 34.5, "static_fp16": 29.0, "adaptive": 24.0,
            "static_int8": 18.5, "ram_only": 10.5}
    j = POLS.index(pol)
    leader(ax, (2 + (j - 2.5) * 0.13, v), LABS[pol], (2.62, absy[pol]), color=COLS[pol], fontsize=11)
ax.set_xlim(-0.6, 3.6)

# B: Exp B phase split
ax = axes[0, 1]
style_axes(ax, "B  Pressure step", ylabel="Wall time (s, median)")
polsB = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
labsB = ["RAM only", "adaptive", "static SSD", "INT8", "static Zlib"]
c1 = [float(B[B.policy == p].phase1_wall_s.median()) for p in polsB]
c2 = [float(B[B.policy == p].phase2_wall_s.median()) for p in polsB]
x = np.arange(len(polsB))
ax.bar(x, c1, color=GRAY_MID, width=0.58, zorder=3)
ax.bar(x, c2, bottom=c1, color=CHARCOAL, width=0.58, zorder=3)
imax = int(np.argmax([a + b for a, b in zip(c1, c2)]))
leader(ax, (imax + 0.29, c1[imax] / 2), "phase 1", (imax + 0.55, c1[imax] / 2), color=INK, fontsize=11.5)
leader(ax, (imax + 0.29, c1[imax] + c2[imax] / 2), "phase 2", (imax + 0.55, c1[imax] + c2[imax] / 2), color=INK, fontsize=11.5)
ax.set_xticks(x); ax.set_xticklabels(labsB, fontsize=11)
ax.set_xlim(-0.6, imax + 1.7)
ax.set_ylim(0, 68)

# C: Exp A ITL at 25% budget
ax = axes[1, 0]
style_axes(ax, "C  Inter-token latency at tight budget", ylabel="Median ITL at 25% budget (ms)")
itls = [float(A[(A.policy == p) & (A.budget_frac == 0.25)].itl_median_s.median()) * 1000 for p in POLS]
ax.bar(range(len(POLS)), itls, color=[COLS[p] for p in POLS], width=0.58, zorder=3)
ax.set_xticks(range(len(POLS))); ax.set_xticklabels([LABS[p] for p in POLS], fontsize=11)

# D: Exp C length scaling (log-log)
ax = axes[1, 1]
style_axes(ax, "D  Length scaling", ylabel="Wall time (s)")
lengths = [(192, C128), (640, C512), (2176, C2048)]
for pol in ["ram_only", "adaptive", "static_ssd", "static_int8"]:
    ys = [float(df[df.policy == pol].wall_s.median()) for _, df in lengths]
    ax.plot([l for l, _ in lengths], ys, "o-", color=COLS[pol], linewidth=2.2, markersize=7, zorder=3)
    ymul = {"static_ssd": 1.0, "static_int8": 1.14, "adaptive": 1.0, "ram_only": 0.80}[pol]
    leader(ax, (2176, ys[-1]), LABS[pol], (2350, ys[-1] * ymul), color=COLS[pol], fontsize=11.5)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks([192, 640, 2176]); ax.set_xticklabels(["128+64", "512+128", "2048+128"], fontsize=10.5)
ax.set_xlim(150, 4200); ax.set_ylim(1.5, 400)
ax.set_xlabel("Total tokens (prompt + gen)", fontsize=11.5)

fig.savefig("research/figures/final/premium/fig08_pressure_lengths.png")
plt.close(fig)
print("saved fig08 frontier")
