"""Fig 9 FRONTIER — concurrency (Exp I corrected rerun). Data identical to
fig09_concurrency.py (exp_i_20261212_224405.csv); rendering only."""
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


def leader(ax, xy, text, xytext, color=INK, fontsize=12, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
data.reset_provenance()
P = data.RESULTS / "exp_i_20261212_224405.csv"
df = pd.read_csv(P)
data._record(P, {"rows": len(df)})
assert len(df) == 75, len(df)

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.30)
add_headline(fig, "Adaptive scales with concurrent contexts")

POLS = [("adaptive", ACCENT, "adaptive"), ("static_ssd", CHARCOAL, "static SSD"), ("ram_only", GRAY_MID, "RAM only")]
for axi, bf in enumerate((1.0, 0.5)):
    ax = axes[axi]
    style_axes(ax, f"{'AB'[axi]}  Budget {int(bf*100)}% budget",
               ylabel="Makespan excl. prefill (s)" if axi == 0 else "")
    for pol, col, lab in POLS:
        xs, ys = [], []
        for n in (1, 2, 4):
            sub = df[(df.n_ctx == n) & (df.budget_frac == bf) & (df.policy == pol)]
            if len(sub) == 0:
                continue
            xs.append(n); ys.append(float(sub.makespan_s.median()))
            ax.scatter([n] * len(sub), sub.makespan_s.to_numpy(), s=55, color=col, alpha=0.55, zorder=2)
        if xs:
            ax.plot(xs, ys, "o-", color=col, linewidth=2.4, markersize=8, zorder=3)
            dy = {("adaptive", 1.0): -1.0, ("ram_only", 1.0): 0.8}.get((pol, bf), 0.0)
            leader(ax, (4, ys[-1]), lab, (4.18, ys[-1] + dy), color=col, fontsize=12)
    ax.set_xticks([1, 2, 4]); ax.set_xticklabels(["1", "2", "4"], fontsize=11.5)
    ax.set_xlabel("Concurrent contexts N", fontsize=11.5)
    ax.set_xlim(0.7, 5.9)

fig.savefig("research/figures/final/premium/fig09_concurrency.png")
plt.close(fig)
print("saved fig09 frontier")
