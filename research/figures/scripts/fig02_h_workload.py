"""Fig 2 — Exp H workload shift, paper style v2 (quiet axes, direct labels,
no legends/grids). Data/logic unchanged from v1; rendering only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, AMBER, AMBER_LT, STEEL, SLATE, VERMILION,
                             FIGSIZE_DOUBLE_TALL, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
v2, _ = data.load_h("v2")
v1, _ = data.load_h("v1")
ORDER = ["ram_only", "static_int8", "static_fp16", "adaptive", "static_ssd", "static_zlib", "static_recompute"]
LABELS = {"ram_only": "RAM", "static_int8": "INT8", "static_fp16": "FP16", "adaptive": "Adaptive",
          "static_ssd": "SSD", "static_zlib": "zlib", "static_recompute": "Recomp."}
COLORS = {"ram_only": SLATE, "static_int8": AMBER, "static_fp16": AMBER_LT, "adaptive": INK,
          "static_ssd": TEAL, "static_zlib": STEEL, "static_recompute": "#CFC6B4"}

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.09, right=0.98, top=0.94, bottom=0.10, hspace=0.62, wspace=0.26)

# A: distributions — median tick + individual points (deterministic spread)
ax = axes[0, 0]; paper_ax(ax, ygrid=True)
for i, pol in enumerate(ORDER):
    vals = np.sort(v2[v2.policy == pol]["makespan_excl_prefill_s"].to_numpy())
    med = float(np.median(vals))
    offs = np.linspace(-0.14, 0.14, len(vals))
    ax.scatter(i + offs, vals, s=26, color=COLORS[pol], zorder=3, linewidths=0)
    ax.plot([i - 0.3, i + 0.3], [med, med], color=COLORS[pol], linewidth=2.6)
    ax.text(i, med * 1.45, f"{med:.2f}", ha="center", fontsize=11, color=COLORS[pol])
ax.set_yscale("log"); ax.set_ylim(0.9, 120)
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels([LABELS[p].replace("Recompute","Recomp.") for p in ORDER], fontsize=10)
ax.set_ylabel("Makespan excl. prefill (s)")
ax.tick_params(axis="x", labelsize=9.5)
panel_head(ax, "A", "Makespan by policy (v2, n=5)")

# B: controller fix — direct v1/v2 labels, no legend
ax = axes[0, 1]; paper_ax(ax, ygrid=True)
pols = ["adaptive", "static_ssd"]
x = np.arange(len(pols)); w = 0.34
for j, (ver, df, col) in enumerate((("v1", v1, "#CFC6B4"), ("v2", v2, INK))):
    meds = [float(np.median(df[df.policy == p]["makespan_excl_prefill_s"])) for p in pols]
    ax.bar(x + (j - 0.5) * w, meds, width=w, color=col)
    for xi, m in zip(x + (j - 0.5) * w, meds):
        ax.text(xi, m + 0.12, f"{m:.2f}", ha="center", fontsize=11)
        ax.text(xi, m + 0.55, ver, ha="center", fontsize=10.5, color="#726F68")
ax.set_xticks(x); ax.set_xticklabels(["Adaptive", "Static SSD"])
ax.set_ylabel("Median makespan excl. prefill (s)")
ax.set_ylim(0, 5.4)
panel_head(ax, "B", "Controller fix (v1 → v2)")

# C: switch-cost decomposition — legend below axes
ax = axes[1, 0]; paper_ax(ax, ygrid=True)
CORDER = ORDER[:-1]
comps = [("switch_snapshot_s", "#A89C87", "snapshot"),
         ("switch_place_s", "#6E6455", "place"),
         ("switch_restore_s", INK, "restore")]
bottom = np.zeros(len(CORDER))
for col, c, lab in comps:
    vals = np.array([float(np.median(v2[v2.policy == p][col])) for p in CORDER])
    ax.bar(range(len(CORDER)), vals, bottom=bottom, color=c, label=lab, width=0.58)
    bottom += vals
excl = np.array([float(np.median(v2[v2.policy == p]["makespan_excl_prefill_s"])) for p in CORDER])
ax.bar(range(len(CORDER)), np.maximum(excl - bottom, 0), bottom=bottom,
       color="#F2EFE7", edgecolor="#D8D4C9", linewidth=0.9, label="decode + other", width=0.58)
ax.set_xticks(range(len(CORDER))); ax.set_xticklabels([LABELS[p] for p in CORDER], fontsize=11)
ax.set_ylabel("Seconds (median of per-run sums)")
ax.tick_params(axis="x", labelsize=9.5)
panel_head(ax, "C", "Switch costs (v2; recompute excl.)")
ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.14))

# D: footprint vs budget line (budget in panel head)
ax = axes[1, 1]; paper_ax(ax, ygrid=True)
tight = 8073216
vals = [float(v2[v2.policy == p]["ram_used"].iloc[0]) / 1e6 for p in ORDER]
ax.bar(range(len(ORDER)), vals, color=[COLORS[p] for p in ORDER], width=0.58)
ax.axhline(tight / 1e6, color=VERMILION, linestyle="--", linewidth=1.4)
for i, v in enumerate(vals):
    ax.text(i, v + 0.6, f"{v:.1f}", ha="center", fontsize=11)
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels([LABELS[p] for p in ORDER], fontsize=11)
ax.set_ylabel("Accounted RAM (MB)")
ax.tick_params(axis="x", labelsize=9.5)
ax.set_ylim(0, 30)
panel_head(ax, "D", "Footprint vs 8.07 MB tight budget")

man = export.save_figure(fig, "fig02_h_workload_shift", {
    "notes": "Panel D uses end-of-run ram_used (statics phase-invariant; adaptive tight-phase enforcement verified by tests + remediation series). EXP H reduced scale vs design (prompts 278/242, gen32, quantum8, block16). Daggers: † non-compliant at tight budget; ‡ compliant but lossy (static INT8). Paper-style v2 rendering (direct labels, no legends in panels A/B/D).",
    "data_availability": "DATA AVAILABLE (H v1+v2 artifacts complete)",
    "n": "5 repeats per policy per version",
})
plt.close(fig)
print("saved fig02")
