"""Fig 9 — Concurrency (Exp I corrected rerun), minimalist paper style.
Makespan by context count N x budget x policy (medians + all runs as dots)."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, FIGSIZE_DOUBLE, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
P = data.RESULTS / "exp_i_20261212_224405.csv"
df = pd.read_csv(P)
data._record(P, {"rows": len(df), "note": "corrected Exp I rerun (truncation fix); supersedes exp_i_220809 truncated run"})
assert len(df) == 75, len(df)  # 3 N x 2 budgets x policies... ram only @1.0: (3*2*2 + 3*1)*5 = 75

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE)
fig.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.20, wspace=0.28)
POLS = [("adaptive", INK, "Adaptive"), ("static_ssd", TEAL, "Static SSD"), ("ram_only", SLATE, "RAM (ref.)")]
for axi, bf in enumerate((1.0, 0.5)):
    ax = axes[axi]; paper_ax(ax, ygrid=True)
    for pol, col, lab in POLS:
        xs, ys = [], []
        for n in (1, 2, 4):
            sub = df[(df.n_ctx == n) & (df.budget_frac == bf) & (df.policy == pol)]
            if len(sub) == 0:
                continue
            xs.append(n); ys.append(float(sub.makespan_s.median()))
            ax.scatter([n] * len(sub), sub.makespan_s.to_numpy(), s=22, color=col, alpha=0.55, zorder=2)
        if xs:
            ax.plot(xs, ys, "o-", color=col, linewidth=2.0, markersize=7, label=lab)
            ax.text(4.18, ys[-1], lab, fontsize=10, color=col, va="center")
    ax.set_xticks([1, 2, 4]); ax.set_xticklabels(["1", "2", "4"], fontsize=11)
    ax.set_xlabel("Concurrent contexts N")
    ax.set_xlim(0.7, 5.6)
    if axi == 0:
        ax.set_ylabel("Makespan excl. prefill (s)")
    panel_head(ax, "AB"[axi], f"Budget {int(bf*100)}%")

man = export.save_figure(fig, "fig09_concurrency", {
    "notes": "Exp I corrected rerun (quantum-truncation fix; gen counts complete). Makespan excludes one-time prefills of all contexts. N=2 tight adaptive/SSD = 0.753x (C10).",
    "data_availability": "DATA AVAILABLE (Exp I corrected rerun complete)",
    "n": "5 reps per cell; dots are individual runs, lines medians",
})
plt.close(fig)
print("saved fig09")
