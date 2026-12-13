"""Fig 11 — Cost-model calibration residuals (Exp J held-out cells, C8).
Panel A: predicted vs actual restore seconds (parity = perfect).
Panel B: per-op MAPE/bias vs v1 (frozen) rates with C8 thresholds from the
stored artifact. v2/v3 refits were worse (stored exp_j_v2/v3 jsons) — the
negative result is part of the figure, not hidden."""
from __future__ import annotations
import json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, VERMILION, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
J = data.load_expj()
cells = J["heldout_cells"]
thr = J.get("C8_thresholds", "")
assert isinstance(thr, str) and "MAPE recompute<=20" in thr and "ssd<=25" in thr, thr
print("C8 thresholds (stored):", thr)

OPS = {"ssd": (TEAL, "s"), "int8": (VERMILION, "P"), "fp16": (INK, "o"), "zlib": (SLATE, "^"), "recompute": (VERMILION, "X")}
fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(wspace=0.38)
ax = axes[0]; paper_ax(ax, ygrid=True)
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    if cs:
        ax.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=70, marker=mk,
                   color=c, label=op, zorder=5)
import numpy as _np
mx = max(max(x["actual_s"], x["pred_s"]) for x in cells) * 1.3
mn = min(min(x["actual_s"], x["pred_s"]) for x in cells) * 0.6
ax.set_xscale("log"); ax.set_yscale("log")
ax.plot([mn, mx], [mn, mx], color=SLATE, linestyle="--", linewidth=1.2)
ax.plot([mn, mx], [mn * 0.8, mx * 0.8], color=SLATE, linestyle=":", linewidth=1.0)
ax.plot([mn, mx], [mn * 1.2, mx * 1.2], color=SLATE, linestyle=":", linewidth=1.0)
ax.set_xlim(mn, mx); ax.set_ylim(mn * 0.7, mx * 1.3)
ax.set_xlabel("Actual restore (s, log)"); ax.set_ylabel("Predicted (s, log)")
ax.legend(frameon=False, fontsize=9.5, loc="lower right")
panel_head(ax, "A", "Held-out parity, log–log (19 cells)")

ax = axes[1]; paper_ax(ax, ygrid=True)
ops = list(J["metrics"].keys())
res_p = pathlib.Path("benchmarks/results")
v3p = sorted(res_p.glob("exp_j_v3_*.json"))
v3 = json.loads(v3p[-1].read_text()) if v3p else {}
for i, op in enumerate(ops):
    m = J["metrics"][op]
    ax.scatter([m["MAPE_pct"]], [i], s=110, marker="o", color=TEAL, zorder=5)
    mv3 = v3.get("metrics_v3", {}).get(op, {}).get("MAPE_pct_v3")
    if mv3 is not None:
        ax.scatter([mv3], [i], s=90, marker="x", color=VERMILION, zorder=5)
ax.set_yticks(range(len(ops))); ax.set_yticklabels([f"{o} {J['metrics'][o]['bias_pct']:+.1f}%" for o in ops], fontsize=10.5)
ax.set_xlabel("MAPE %  (● v1 frozen   × v3 refit)")
th = 20  # stored string: recompute<=20, decomp<=20, ssd<=25 (see assert above)
ax.axvline(th, color=VERMILION, linestyle="--", linewidth=1.4)
ax.text(th + 0.4, len(ops) - 0.4, f"C8 threshold ≤{th}%", fontsize=10.5, color=VERMILION, va="center")
panel_head(ax, "B", "MAPE by op — C8 FAIL stands")

man = export.save_figure(fig, "fig11_residuals", {
    "stats_method": "stored Exp J held-out cells (19); MAPE recomputed by loader assert n=19",
    "data_availability": "DATA AVAILABLE (exp_j + exp_j_v3 stored)",
    "n": "19 held-out cells (ssd5 int8_5 fp16_3 zlib_3 recompute_3)", "C8_verdict": "FAIL (thresholds in exp_j json)"})
plt.close(fig)
print("saved fig11")
