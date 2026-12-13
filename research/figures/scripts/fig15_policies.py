"""Fig 15 — Demotion policy comparison (recorded interleaved trace replay).
Wasted demotions (demoted but accessed next phase) per policy; 35% budget
forces 65% demotion so precision ceiling <1 by construction — oracle shows
the best achievable on this trace. cost_adaptive==oracle here because the
workload's cold set is exactly the inactive sequence (stated, not hidden)."""
from __future__ import annotations
import glob, json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, VERMILION, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
p = pathlib.Path(sorted(glob.glob("benchmarks/results/exp_policies_*.json"), key=lambda x: pathlib.Path(x).stat().st_mtime)[-1])
data._record(p.resolve())
d = json.loads(p.read_text())
pol = d["policies"]
order = ["static_oldest", "lru", "lfu", "cost_adaptive", "oracle"]
labels = ["static\noldest", "LRU", "LFU", "cost-\nadaptive", "oracle\n(bound)"]
cols = [SLATE, SLATE, SLATE, TEAL, VERMILION]

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
ax = axes[0]; paper_ax(ax, ygrid=True)
xs = np.arange(len(order))
ax.bar(xs, [pol[o]["wasted"] for o in order], width=0.58, color=cols, zorder=3)
for x, o in zip(xs, order):
    ax.text(x, pol[o]["wasted"] + 3, str(pol[o]["wasted"]), ha="center", fontsize=11.5, color=INK)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=10.5)
ax.set_ylabel("Wasted demotions (blocks)")
ax.set_ylim(0, max(pol[o]["wasted"] for o in order) * 1.22)
panel_head(ax, "A", f"Wasted demotions (35% budget, {pol['oracle']['demotions']} total)")

ax = axes[1]; paper_ax(ax, ygrid=True)
prec = [pol[o]["precision"] for o in order]; rec = [pol[o]["recall"] for o in order]
b = 0.36
ax.bar(xs - b/2, prec, width=b, color=TEAL, label="precision", zorder=3)
ax.bar(xs + b/2, rec, width=b, color=INK, label="recall", zorder=3)
ax.set_xticks(xs); ax.set_xticklabels(labels, fontsize=10.5)
ax.set_ylabel("Precision / recall vs cold set")
ax.set_ylim(0, 1.15)
ax.legend(frameon=False, fontsize=10.5, loc="upper left")
panel_head(ax, "B", "Demotion precision / recall")

man = export.save_figure(fig, "fig15_policies", {
    "stats_method": "offline replay on recorded interleaved trace (exp_policies); oracle = future-access bound, non-deployable",
    "data_availability": "DATA AVAILABLE (exp_policies artifact)",
    "n": "4 decision boundaries; 196 demotions/policy; schedule-derived trace (attention reads active seq KV)"})
plt.close(fig)
print("saved fig15")
