"""Fig 13 FRONTIER — cross-model llama.cpp managed inference (n=1/arm).
Data identical to fig13_cross_model.py (demo_llamacpp + exp_llama_sweep); rendering only."""
from __future__ import annotations
import glob, json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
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
demo_p = pathlib.Path(sorted(glob.glob("benchmarks/results/demo_llamacpp_*.json"))[-1])
sweep_p = pathlib.Path(sorted(glob.glob("benchmarks/results/exp_llama_sweep_*.json"))[-1])
data._record(demo_p.resolve()); data._record(sweep_p.resolve())
demo = json.loads(demo_p.read_text()); sweep = json.loads(sweep_p.read_text())

rows = []
for name, m in sweep["models"].items():
    lab = name.replace("smollm2-", "").replace("-q8_0", " Q8").replace("-q4_0", " Q4")
    rows.append((lab, m["unmanaged_wall_s"], m["adaptive_phases_s"], m["adaptive_n_match"]))
    print(f"{lab}: unmanaged={m['unmanaged_wall_s']:.2f}s match={m['adaptive_n_match']}/24 phases={m['adaptive_phases_s']}")

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.30)
add_headline(fig, "Managed inference matches across models")

ax = axes[0]
style_axes(ax, "A  Unmanaged llama.cpp wall time", ylabel="Unmanaged wall (s)")
xs = np.arange(len(rows))
ax.bar(xs, [r[1] for r in rows], width=0.55, color=GRAY_MID, zorder=3)
ax.set_xticks(xs); ax.set_xticklabels([r[0] for r in rows], fontsize=11.5)
ax.set_ylim(0, max(r[1] for r in rows) * 1.18)

ax = axes[1]
style_axes(ax, "B  Adaptive phase times", ylabel="Phase time (s)")
snap = [r[2]["snapshot_s"] for r in rows]; dem = [r[2]["demote_s"] for r in rows]; res = [r[2]["restore_s"] for r in rows]
b = 0.22
ax.bar(xs - b, snap, width=b, color=GRAY_MID, zorder=3)
ax.bar(xs, dem, width=b, color=ACCENT, zorder=3)
ax.bar(xs + b, res, width=b, color=CHARCOAL, zorder=3)
ymax = max(max(snap), max(dem), max(res))
# phase name labels above the tallest bar of each phase (first group)
for dx, vals, lab, c in ((-b, snap, "snapshot", GRAY_DARK), (0, dem, "demote", ACCENT), (b, res, "restore", CHARCOAL)):
    i = int(np.argmax(vals))
    leader(ax, (i + dx, vals[i]), lab, (i + dx, vals[i] + ymax * 0.10), color=c, fontsize=12, ha="center")
ax.set_xticks(xs); ax.set_xticklabels([r[0] for r in rows], fontsize=11.5)
ax.set_ylim(0, ymax * 1.30)

fig.savefig("research/figures/final/premium/fig13_cross_model.png")
plt.close(fig)
print("saved fig13 frontier")
