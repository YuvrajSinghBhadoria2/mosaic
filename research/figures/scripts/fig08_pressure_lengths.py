"""Fig 8 — Stable budgets, pressure step, lengths (Exps A/B/C), paper style.
Data: exp_A_20261212_191845.csv, exp_B_20261212_183432.csv,
exp_C_128/512/2048 CSVs (all completed artifacts; asserts in loaders via
analysis_c23456 cross-checks). Run only after remediation queue completes.
"""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, AMBER, AMBER_LT, STEEL, SLATE,
                             FIGSIZE_DOUBLE_TALL, apply_style, paper_ax, panel_head)

apply_style()
R = data.RESULTS
data.reset_provenance()
A = pd.read_csv(R / "exp_A_20261212_191845.csv"); data._record(R / "exp_A_20261212_191845.csv", {"rows": len(A)})
B = pd.read_csv(R / "exp_B_20261212_183432.csv"); data._record(R / "exp_B_20261212_183432.csv", {"rows": len(B)})
C128 = pd.read_csv(R / "exp_C_128_20261212_192155.csv"); data._record(R / "exp_C_128_20261212_192155.csv", {"rows": len(C128)})
C512 = pd.read_csv(R / "exp_C_512_20261212_193431.csv"); data._record(R / "exp_C_512_20261212_193431.csv", {"rows": len(C512)})
C2048 = pd.read_csv(R / "exp_C_2048_20261212_204258.csv"); data._record(R / "exp_C_2048_20261212_204258.csv", {"rows": len(C2048)})
assert (A.argmax_match.eq(128) | A.policy.isin(["static_int8", "static_fp16"])).all()

POLS = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib", "static_fp16"]
COLS = {"ram_only": SLATE, "adaptive": INK, "static_ssd": TEAL, "static_int8": AMBER,
        "static_zlib": STEEL, "static_fp16": AMBER_LT}
LABS = {"ram_only": "RAM", "adaptive": "Adaptive", "static_ssd": "SSD",
        "static_int8": "INT8", "static_zlib": "zlib", "static_fp16": "FP16"}

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.09, right=0.98, top=0.94, bottom=0.10, hspace=0.60, wspace=0.26)

# A: Exp A wall by budget (bars = median, dots = runs)
ax = axes[0, 0]; paper_ax(ax, ygrid=True)
budgets = [1.0, 0.5, 0.25]
x = np.arange(len(budgets))
for j, pol in enumerate(POLS):
    w = 0.13
    meds = [float(A[(A.policy == pol) & (A.budget_frac == bf)].wall_s.median()) for bf in budgets]
    ax.bar(x + (j - 2.5) * w, meds, width=w * 0.9, color=COLS[pol])
ax.set_xticks(x); ax.set_xticklabels(["100%", "50%", "25%"], fontsize=11)
ax.set_ylabel("Wall time (s)")
tx = 2.62
for pol in POLS:
    v = float(A[(A.policy == pol) & (A.budget_frac == 0.25)].wall_s.median())
    absy = {"static_zlib": v, "static_ssd": 34.5, "static_fp16": 29.0, "adaptive": 24.0,
            "static_int8": 18.5, "ram_only": 10.5}
    ax.text(tx, absy[pol], LABS[pol], fontsize=9.5, color=COLS[pol], va="center")
ax.set_xlim(-0.6, 3.4)
panel_head(ax, "A", "Stable budgets (Exp A)")

# B: Exp B phase split
ax = axes[0, 1]; paper_ax(ax, ygrid=True)
polsB = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
labsB = ["RAM", "Adaptive", "SSD", "INT8", "zlib"]
c1 = [float(B[B.policy == p].phase1_wall_s.median()) for p in polsB]
c2 = [float(B[B.policy == p].phase2_wall_s.median()) for p in polsB]
x = np.arange(len(polsB))
ax.bar(x, c1, color="#A89C87", width=0.58, label="Phase 1 (100%)")
ax.bar(x, c2, bottom=c1, color=INK, width=0.58, label="Phase 2 (25%)")
for i, (a, b) in enumerate(zip(c1, c2)):
    ax.text(i, a + b + 1.2, f"{a + b:.1f}s", ha="center", fontsize=10)
ax.set_xticks(x); ax.set_xticklabels(labsB, fontsize=10)
ax.set_ylabel("Wall time (s, median)")
ax.set_ylim(0, 68)
panel_head(ax, "B", "Pressure step (Exp B)")
ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.14))

# C: Exp A ITL at 25% budget
ax = axes[1, 0]; paper_ax(ax, ygrid=True)
itls = [float(A[(A.policy == p) & (A.budget_frac == 0.25)].itl_median_s.median()) * 1000 for p in POLS]
ax.bar(range(len(POLS)), itls, color=[COLS[p] for p in POLS], width=0.58)
for i, v in enumerate(itls):
    ax.text(i, v + 1.5, f"{v:.0f}", ha="center", fontsize=10)
ax.set_xticks(range(len(POLS))); ax.set_xticklabels(["RAM", "Adapt.", "SSD", "INT8", "zlib", "FP16"], fontsize=9.5)
ax.set_ylabel("Median ITL at 25% budget (ms)")
panel_head(ax, "C", "Inter-token latency (Exp A)")

# D: Exp C length scaling (log y)
ax = axes[1, 1]; paper_ax(ax, ygrid=True)
lengths = [(192, C128), (640, C512), (2176, C2048)]
for pol in ["ram_only", "adaptive", "static_ssd", "static_int8"]:
    ys = [float(df[df.policy == pol].wall_s.median()) for _, df in lengths]
    ax.plot([l for l, _ in lengths], ys, "o-", color=COLS[pol], linewidth=1.9, markersize=6)
    ymul = {"static_ssd": 1.0, "static_int8": 1.14, "adaptive": 1.0, "ram_only": 0.80}[pol]
    ax.text(2350, ys[-1] * ymul, LABS[pol], fontsize=9.5, color=COLS[pol], va="center")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks([192, 640, 2176]); ax.set_xticklabels(["128+64", "512+128", "2048+128"], fontsize=9.5)
ax.set_xlim(150, 4200); ax.set_ylim(1.5, 400)
ax.set_xlabel("Total tokens (prompt + gen)")
ax.set_ylabel("Wall time (s)")
panel_head(ax, "D", "Length scaling (Exp C)")

man = export.save_figure(fig, "fig08_pressure_lengths", {
    "notes": "Exp A: budgets 100/50/25% constant, gen128 block64. Exp B: 100->25% at gen64. Exp C: 2048-cell reps=3, 4096 infeasible (ctx cap). Paper-style rendering; direct end labels in A/D.",
    "data_availability": "DATA AVAILABLE (Exp A/B/C artifacts complete)",
    "n": "A/B reps 5; C reps 5 (128/512), 3 (2048)",
})
plt.close(fig)
print("saved fig08")
