"""Fig 3 — Adaptive controller behaviour, paper style v2.
Decisions (H v2 logs), Exp B pressure response, accounted trajectory,
Exp J held-out calibration. Rendering only; data/logic unchanged."""
from __future__ import annotations
import json, sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, AMBER, STEEL, SLATE,
                             FIGSIZE_DOUBLE_TALL, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
dec = data.load_decisions("v2")
B, _ = data.load_expB()
series = json.loads((data.RESULTS / "exp_B_20261212_183432_series.json").read_text())
data._record(data.RESULTS / "exp_B_20261212_183432_series.json", {})
J = data.load_expj()

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.09, right=0.98, top=0.94, bottom=0.11, hspace=0.62, wspace=0.26)

# A: predicted costs in µs (human units, log axis)
ax = axes[0, 0]; paper_ax(ax)
cols = [("alt_ram_s", "Retain", SLATE), ("alt_ssd_s", "SSD", TEAL),
        ("alt_decomp_s", "Decompress", STEEL), ("alt_recompute_s", "Recompute", "#CFC6B4")]
for i, (c, lab, col) in enumerate(cols):
    v_us = float(np.median(dec[c])) * 1e6
    ax.bar(i, v_us, color=col, width=0.58)
    txt = f"{v_us:.1f} µs" if v_us < 1000 else f"{v_us/1000:.0f} ms"
    ax.text(i, v_us * 1.35, txt, ha="center", fontsize=11)
ax.set_yscale("log"); ax.set_ylim(1, 4e5)
ax.set_xticks(range(4)); ax.set_xticklabels([c[1] for c in cols], fontsize=11)
ax.set_ylabel("Median predicted cost (log scale)")
ax.text(0.01, 0.94, "chosen in all 10,291 decisions: SSD", transform=ax.transAxes, fontsize=11, color="#5E5D59", va="top")
panel_head(ax, "A", "Predicted costs (H v2)")

# B: Exp B phase walls — legend below
ax = axes[0, 1]; paper_ax(ax, ygrid=True)
pols = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
labs = ["RAM", "Adaptive", "SSD", "INT8 (lossy)", "zlib"]
c1 = [float(np.median(B[B.policy == p].phase1_wall_s)) for p in pols]
c2 = [float(np.median(B[B.policy == p].phase2_wall_s)) for p in pols]
x = np.arange(len(pols))
ax.bar(x, c1, color="#A89C87", width=0.58, label="Phase 1 (100% budget)")
ax.bar(x, c2, bottom=c1, color=INK, width=0.58, label="Phase 2 (25% after gen 64)")
for i, (a, b) in enumerate(zip(c1, c2)):
    ax.text(i, a + b + 1.2, f"{a + b:.1f}s", ha="center", fontsize=11)
ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=11)
ax.set_ylabel("Wall time (s, median)")
ax.set_ylim(0, 68)
panel_head(ax, "B", "Pressure-step response (Exp B)")
ax.legend(frameon=False, fontsize=10.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.13))

# C: accounted trajectory — direct line labels, no legend
ax = axes[1, 0]; paper_ax(ax, ygrid=True)
row = [r for r in series if r["policy"] == "adaptive" and r["rep"] == 0][0]
acc = np.array(row["accounted_samples"], dtype=float) / 1e6
gen_pos = np.arange(len(acc)) - 512
req_mb = (512 + 128) * 46080 / 1e6
ax.plot(gen_pos, acc, color=INK, linewidth=1.8)
ax.axhline(req_mb, color="#A89C87", linestyle=":", linewidth=1.4)
ax.axhline(req_mb * 0.25, color="#B0532F", linestyle="--", linewidth=1.4)
ax.axvline(64, color="#B0532F", linestyle=":", linewidth=1.2)
ax.text(30, 25.5, "adaptive", fontsize=11.5, color=INK)
ax.text(132, req_mb + 0.7, f"100% ({req_mb:.1f} MB)", fontsize=11, color="#6E6455", ha="right")
ax.text(132, req_mb * 0.25 + 0.7, f"25% after 64 ({req_mb*0.25:.1f} MB)", fontsize=11, color="#B0532F", ha="right")
ax.set_xlim(-20, 140); ax.set_ylim(0, 32)
ax.set_xlabel("Generation token")
ax.set_ylabel("Accounted RAM (MB)")
panel_head(ax, "C", "Accounted trajectory (Exp B)")

# D: held-out calibration — direct labels at clusters
ax = axes[1, 1]; paper_ax(ax)
opstyle = {"ssd": (TEAL, "o"), "int8": (AMBER, "P"), "fp16": (STEEL, "v"),
           "zlib": (STEEL, "D"), "recompute": (SLATE, "x")}
offsets = {"ssd": (8, 8), "int8": (-52, -14), "fp16": (8, -16), "zlib": (8, 8), "recompute": (-96, -18)}
for op, (c, mk) in opstyle.items():
    cells = [h for h in J["heldout_cells"] if h["op"] == op]
    ax.scatter([h["pred_s"] for h in cells], [h["actual_s"] for h in cells],
               color=c, marker=mk, s=110, edgecolors="white", linewidths=0.6, zorder=3)
    mx = float(np.median([h["pred_s"] for h in cells])); my = float(np.median([h["actual_s"] for h in cells]))
    dx, dy = offsets[op]
    ax.annotate(f"{op} {J['metrics'][op]['MAPE_pct']:.1f}%", (mx, my), textcoords="offset points",
                xytext=(dx, dy), fontsize=11, color="#141413")
lims = [1e-3, 1e2]
ax.plot(lims, lims, color="#141413", linestyle="--", linewidth=1.0)
ax.text(0.98, 0.04, "y = x", transform=ax.transAxes, fontsize=11, color="#141413", ha="right")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(lims); ax.set_ylim(8e-4, 1.4e2)
ax.set_xlabel("Predicted (frozen model, s)")
ax.set_ylabel("Measured held-out (s)")
panel_head(ax, "D", "Held-out calibration (Exp J)")

man = export.save_figure(fig, "fig03_controller_behaviour", {
    "notes": "Panel A medians over 10,291 v2 decision-log rows (all actions ssd_raw), shown in µs/ms. Panel C: rep0 adaptive series; time-to-replan=0 tokens at the 64-token block boundary. Panel D: 19 held-out cells; C8 FAIL details in exp_j JSON. Paper-style v2 rendering (direct labels, legend only in B below axes).",
    "data_availability": "DATA AVAILABLE (H v2 decisions + Exp B + Exp J artifacts complete)",
    "n": "decisions 10,291; Exp B reps 5; Exp J cells 19",
})
plt.close(fig)
print("saved fig03")
