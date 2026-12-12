"""Fig 7 — SSD access patterns (Exp E), paper style v2.
Warm / direct-ish (F_NOCACHE) / cold-ish x layouts x access orders.
Lines with direct end labels replace grouped bars/legends."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
df, summ = data.load_expe()

TIERS = {"warm": ("Warm", TEAL, "-"), "direct": ("Direct-ish", INK, "--"),
         "coldish": ("Cold-ish", SLATE, ":")}
SIZES = [16, 64, 256]

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.10, right=0.98, top=0.94, bottom=0.11, hspace=0.62, wspace=0.28)

def mbps(ax, layout, title, letter):
    for tier, (lab, c, ls) in TIERS.items():
        ys = []
        for sz in SIZES:
            r = df[(df.tier == tier) & (df.layout == layout) & (df.block_tok_equiv == sz) & (df.access == "sequential")]
            ys.append(float(r.effective_mbps.iloc[0]))
        ax.plot(SIZES, ys, ls, color=c, marker="o", markersize=5, linewidth=1.8)
        yoff = {"Warm": 220, "Direct-ish": -220, "Cold-ish": 20}[lab]
        ax.text(290, ys[-1] + yoff, lab, fontsize=11.5, color=c, va="center")
    ax.set_xscale("log", base=2)
    ax.set_xticks(SIZES); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.set_xlim(13, 900)
    ax.set_xlabel("Block size (tokens)")
    ax.set_ylabel("MB/s")
    paper_ax(ax, ygrid=True)
    panel_head(ax, letter, title)

mbps(axes[0, 0], "single", "Single-file (sequential)", "A")
mbps(axes[0, 1], "perblock", "File-per-block (sequential)", "B")

ax = axes[1, 0]; paper_ax(ax, ygrid=True)
for tier, (lab, c, ls) in TIERS.items():
    ys = []
    for sz in SIZES:
        r = df[(df.tier == tier) & (df.layout == "single") & (df.block_tok_equiv == sz) & (df.access == "sequential")]
        ys.append(float(r.p95_ms.iloc[0]))
    ax.plot(SIZES, ys, ls, color=c, marker="o", markersize=5, linewidth=1.8)
    yoff = {"Warm": -0.85, "Direct-ish": 0.1, "Cold-ish": 0.95}[lab]
    ax.text(290, ys[-1] + yoff, lab, fontsize=11.5, color=c, va="center")
ax.set_xscale("log", base=2)
ax.set_xticks(SIZES); ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
ax.set_xlim(13, 900)
ax.set_xlabel("Block size (tokens)")
ax.set_ylabel("p95 latency (ms)")
panel_head(ax, "C", "p95 latency (single-file)")

ax = axes[1, 1]; paper_ax(ax, ygrid=True)
rows64 = df[df.block_tok_equiv == 64]
groups = sorted(rows64.groupby(["tier", "layout"]), key=lambda kv: (kv[0][0], kv[0][1]))
tier_col = {"warm": TEAL, "direct": INK, "coldish": SLATE}
for i, ((tier, layout), g) in enumerate(groups):
    seq = float(g[g.access == "sequential"].effective_mbps.iloc[0])
    rnd = float(g[g.access == "random"].effective_mbps.iloc[0])
    ax.bar(i - 0.2, seq, width=0.4, color=tier_col[tier], label="sequential" if i == 0 else None)
    ax.bar(i + 0.2, rnd, width=0.4, color=tier_col[tier], alpha=0.45, edgecolor=tier_col[tier], linewidth=0.8,
           label="random" if i == 0 else None)
ax.text(-0.55, 3520, "sequential", fontsize=10, color="#141413")
ax.text(1.15, 3520, "random", fontsize=10, color="#726F68")
ax.set_xticks(range(len(groups)))
ax.set_xticklabels(["cold·pb", "cold·si", "dir·pb", "dir·si", "warm·pb", "warm·si"], fontsize=9.5)
ax.set_ylabel("Effective MB/s (64-token blocks)")
ax.set_ylim(0, 3850)
panel_head(ax, "D", "Access order (64-token blocks)")

man = export.save_figure(fig, "fig07_ssd_patterns", {
    "notes": "Direct-ish = F_NOCACHE (macOS has no O_DIRECT); cold-ish = fresh fsync'd file + F_NOCACHE read, never claimed true-cold. Layout comparator is syscall-level (Python os.pread), MOSAIC tier itself is file-per-block. Paper-style v2: lines with direct end labels replace grouped bars/legends.",
    "data_availability": "DATA AVAILABLE (Exp E complete)",
    "n": "iters: warm/direct 10 reps, cold-ish 5 fresh-file reps per cell (36 cells)",
})
plt.close(fig)
print("saved fig07")
