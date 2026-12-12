"""Fig 5 — Retrieval vs recomputation (Exp G + G2 rerun), paper style v2.
L=64..2048, methods incl. SSD direct-ish (F_NOCACHE). Negative result:
replay >> SSD restore everywhere; no crossover to 2048."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mosaicfig import data, export
from mosaicfig.style import (TEAL, AMBER, AMBER_LT, STEEL, SLATE, VERMILION,
                             FIGSIZE_DOUBLE, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
G2P = data.RESULTS / "exp_g2_20261212_213540.csv"
g2 = pd.read_csv(G2P)
data._record(G2P, {"rows": len(g2), "note": "G2 rerun (script fixed after first-run CSV-save crash); supersedes crossover_171211 for L<=2048 panels"})
assert set(g2.prefix_len.unique()) == {64, 128, 256, 512, 1024, 2048}

fig, axes = plt.subplots(1, 3, figsize=FIGSIZE_DOUBLE, gridspec_kw={"width_ratios": [1.3, 1.0, 1.0]})
fig.subplots_adjust(left=0.08, right=0.98, top=0.88, bottom=0.20, wspace=0.32)

def series(method):
    sub = g2[g2.method == method].sort_values("prefix_len")
    return sub.prefix_len.to_numpy(), sub.restore_s_median.to_numpy(float)

ax = axes[0]; paper_ax(ax, ygrid=True)
for method, c, mk, lab, ls in [
        ("ssd_warm", TEAL, "o", "SSD restore", "-"),
        ("ssd_direct", SLATE, "s", "SSD direct-ish", "--"),
        ("int8_ram", AMBER, "P", "INT8 dequant", "--"),
        ("fp16_ram", AMBER_LT, "v", "FP16 dequant", "--")]:
    L, v = series(method)
    ax.plot(L, v, ls, color=c, marker=mk, markersize=6, linewidth=2.0)
    yoff = {"SSD restore": 0.72, "SSD direct-ish": 1.45, "INT8 dequant": 1.0, "FP16 dequant": 1.0}[lab]
    ax.text(2250, v[-1] * yoff, lab, fontsize=10, color=c, va="center")
ax.set_yscale("log"); ax.set_xlim(50, 5200); ax.set_ylim(0.0015, 3)
ax.set_xlabel("Prefix length L (tokens)")
ax.set_ylabel("Restore time (s)")
panel_head(ax, "A", "Retrieval restore")

ax = axes[1]; paper_ax(ax, ygrid=True)
L, v = series("recompute")
ax.plot(L, v, ":x", color=SLATE, marker="x", markersize=8, linewidth=2.0)
ax.text(L[0], v[0] * 1.6, f"{v[0]:.1f}s", ha="center", fontsize=10, color="#5E5D59")
ax.text(L[-1], v[-1] * 0.82, f"{v[-1]:.1f}s", ha="center", fontsize=10, color="#5E5D59")
pt = v / L * 1000
ax.text(0.04, 0.94, f"{pt.min():.1f}-{pt.max():.1f} ms/token", transform=ax.transAxes, fontsize=10, color="#5E5D59", va="top")
ax.set_xlabel("Prefix length L (tokens)")
ax.set_ylabel("Replay time (s)")
ax.set_ylim(0, 72)
panel_head(ax, "B", "Recompute replay")

ax = axes[2]; paper_ax(ax, ygrid=True)
_, ssd = series("ssd_warm")
ratios = v / ssd
ax.bar(range(len(L)), ratios, color=VERMILION, alpha=0.9, width=0.58)
for i, r in enumerate(ratios):
    ax.text(i, r + 4, f"{r:.0f}x", ha="center", fontsize=10, fontweight="bold")
ax.set_xticks(range(len(L))); ax.set_xticklabels([str(int(x)) for x in L], fontsize=10)
ax.set_xlabel("Prefix length L (tokens)")
ax.set_ylabel("Replay / SSD-restore ratio")
ax.set_ylim(0, 210)
panel_head(ax, "C", "Ratio — no crossover")

man = export.save_figure(fig, "fig05_recompute_vs_ssd", {
    "notes": "G2 rerun exp_g2_20261212_213540 (L=64..2048 incl SSD direct-ish F_NOCACHE arm; lossless logit diffs 0.0 at all L/methods in G2 log). Original crossover_171211 retained untouched. No crossover in [64,2048].",
    "data_availability": "DATA AVAILABLE (G2 rerun complete; supersedes crossover for L<=2048 panels)",
    "n": "medians of 3 iters per cell (2 for replay at L=2048)",
})
plt.close(fig)
print("saved fig05")
