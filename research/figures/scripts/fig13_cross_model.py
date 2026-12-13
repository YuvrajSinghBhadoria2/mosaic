"""Fig 13 — Cross-model llama.cpp managed inference (V2 sweep, n=1/arm labelled).
Panel A: unmanaged wall (s) per model. Panel B: adaptive-managed phase times
(snapshot/demote/restore) + tokens-match annotation. All values from stored
demo_llamacpp + exp_llama_sweep artifacts; n=1 exploratory — no CI claimed."""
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
demo_p = pathlib.Path(sorted(glob.glob("benchmarks/results/demo_llamacpp_*.json"))[-1])
sweep_p = pathlib.Path(sorted(glob.glob("benchmarks/results/exp_llama_sweep_*.json"))[-1])
data._record(demo_p.resolve()); data._record(sweep_p.resolve())
demo = json.loads(demo_p.read_text()); sweep = json.loads(sweep_p.read_text())

# sweep covers all 3 models (incl. 135M); demo adds its own 135M run -> use sweep only for x-axis dedupe
rows = []
for name, m in sweep["models"].items():
    lab = name.replace("smollm2-", "").replace("-q8_0", " Q8").replace("-q4_0", " Q4")
    rows.append((lab, m["unmanaged_wall_s"], m["adaptive_phases_s"], m["adaptive_n_match"]))

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
ax = axes[0]; paper_ax(ax, ygrid=True)
xs = np.arange(len(rows))
ax.bar(xs, [r[1] for r in rows], width=0.55, color=SLATE, zorder=3)
for x, r in zip(xs, rows):
    ax.text(x, r[1] + 0.4, f"{r[1]:.1f}s", ha="center", fontsize=11.5, color=INK)
ax.set_xticks(xs); ax.set_xticklabels([r[0] for r in rows], fontsize=11)
ax.set_ylabel("Unmanaged wall, prefill256+gen24 (s)")
ax.set_ylim(0, max(r[1] for r in rows) * 1.18)
panel_head(ax, "A", "Unmanaged llama.cpp wall (n=1)")

ax = axes[1]; paper_ax(ax, ygrid=True)
snap = [r[2]["snapshot_s"] for r in rows]; dem = [r[2]["demote_s"] for r in rows]; res = [r[2]["restore_s"] for r in rows]
b = 0.22
ax.bar(xs - b, snap, width=b, color=TEAL, label="snapshot", zorder=3)
ax.bar(xs, dem, width=b, color=INK, label="demote (controller)", zorder=3)
ax.bar(xs + b, res, width=b, color=VERMILION, label="restore", zorder=3)
ax.set_xticks(xs); ax.set_xticklabels([f"{r[0]}\n{r[3]}/24 tok" for r in rows], fontsize=10.5)
ax.set_ylabel("Phase time (s)")
ax.set_ylim(0, max(max(snap), max(dem), max(res)) * 1.35)
ax.legend(frameon=False, fontsize=10, loc="upper left")
panel_head(ax, "B", "Adaptive phases + token match (n=1)")

man = export.save_figure(fig, "fig13_cross_model", {
    "stats_method": "single recorded runs per model/arm (labelled n=1, no uncertainty claimed)",
    "data_availability": "DATA AVAILABLE (demo_llamacpp + exp_llama_sweep artifacts)",
    "n": "1 run per model per arm; prompt 256, gen 24, TPB=8, threads=4"})
plt.close(fig)
print("saved fig13")
