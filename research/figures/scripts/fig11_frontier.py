"""Fig 11 FRONTIER — cost-model calibration residuals (Exp J, C8).
Data identical to fig11_residuals.py (load_expj + exp_j_v3); rendering only."""
from __future__ import annotations
import json, pathlib, sys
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
J = data.load_expj()
cells = J["heldout_cells"]
thr = J.get("C8_thresholds", "")
assert isinstance(thr, str) and "MAPE recompute<=20" in thr and "ssd<=25" in thr, thr

OPS = {"ssd": (CHARCOAL, "s"), "int8": (ACCENT, "P"), "fp16": (INK, "o"),
       "zlib": (GRAY_MID, "^"), "recompute": (GRAY_DARK, "X")}
fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.34)
add_headline(fig, "Cost model fails held-out prediction")

ax = axes[0]
style_axes(ax, "A  Held-out parity, log-log", ylabel="Predicted (s)")
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    if cs:
        ax.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=90, marker=mk,
                   color=c, zorder=5)
mx = max(max(x["actual_s"], x["pred_s"]) for x in cells) * 1.3
mn = min(min(x["actual_s"], x["pred_s"]) for x in cells) * 0.6
ax.set_xscale("log"); ax.set_yscale("log")
ax.plot([mn, mx], [mn, mx], color=GRAY_MID, linestyle="--", linewidth=1.2, zorder=2)
ax.plot([mn, mx], [mn * 0.8, mx * 0.8], color=GRAY_LIGHT, linestyle=":", linewidth=1.0, zorder=2)
ax.plot([mn, mx], [mn * 1.2, mx * 1.2], color=GRAY_LIGHT, linestyle=":", linewidth=1.0, zorder=2)
ax.text(0.97, 0.05, "parity", transform=ax.transAxes, fontsize=12, color=GRAY_DARK, ha="right", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.set_xlim(mn, mx); ax.set_ylim(mn * 0.7, mx * 1.3)
ax.set_xlabel("Actual restore (s, log)", fontsize=11.5)
# name-only cluster labels at medians (data-coord anchors, leaders)
anchors = {"ssd": (0.055, 0.16), "int8": (0.0018, 0.0032), "fp16": (0.045, 0.006),
           "zlib": (0.17, 0.55), "recompute": (2.2, 3.2)}
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    if not cs:
        continue
    mxm = float(np.median([x["actual_s"] for x in cs])); mym = float(np.median([x["pred_s"] for x in cs]))
    leader(ax, (mxm, mym), op, anchors[op], color=c, fontsize=12)

ax = axes[1]
style_axes(ax, "B  MAPE by operation", ylabel="")
ops = list(J["metrics"].keys())
res_p = pathlib.Path("benchmarks/results")
v3p = sorted(res_p.glob("exp_j_v3_*.json"))
v3 = json.loads(v3p[-1].read_text()) if v3p else {}
for i, op in enumerate(ops):
    m = J["metrics"][op]
    c1 = ACCENT if op == "int8" else CHARCOAL
    c3 = ACCENT if op == "int8" else GRAY_MID
    ax.scatter([m["MAPE_pct"]], [i], s=130, marker="o", color=c1, zorder=5)
    mv3 = v3.get("metrics_v3", {}).get(op, {}).get("MAPE_pct_v3")
    if mv3 is not None:
        ax.scatter([mv3], [i], s=110, marker="x", color=c3, zorder=5)
ax.set_yticks(range(len(ops))); ax.set_yticklabels(ops, fontsize=12)
ax.set_xlabel("MAPE (%)", fontsize=11.5)
th = 20
ax.axvline(th, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=2)
ax.text(th + 0.5, -0.48, "threshold", fontsize=11.5, color=GRAY_DARK, va="center", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
# series identification (name-only, no legend box): glyph + name at top-right inside
ax.text(0.98, 0.97, "\u25cf v1", transform=ax.transAxes, fontsize=12, fontfamily="DejaVu Sans", color=CHARCOAL, ha="right", va="top", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.text(0.98, 0.88, "\u00d7 v3", transform=ax.transAxes, fontsize=12, fontfamily="DejaVu Sans", color=GRAY_MID, ha="right", va="top", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))

fig.savefig("research/figures/final/premium/fig11_residuals.png")
plt.close(fig)
print("saved fig11 frontier")
