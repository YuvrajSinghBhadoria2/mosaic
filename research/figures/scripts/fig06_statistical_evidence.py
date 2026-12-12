"""Fig 6 — Statistical evidence for C1, paper style v2.
Recomputes preregistered bootstrap from raw paired CSVs (seed 20261212,
B=10000) and asserts agreement with bootstrap_c1.json. No suptitle;
direct labels; no legends."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import matplotlib.ticker as _ticker
import numpy as np
from mosaicfig import data, export, stats
from mosaicfig.style import (INK, TEAL, AMBER, SLATE, VERMILION, POLICY_STYLE,
                             FIGSIZE_DOUBLE_TALL, apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
v2, _ = data.load_h("v2")
v1, _ = data.load_h("v1")
boot = data.load_bootstrap()
abl = data.load_ablations()


def paired(df, pol):
    sub = df[df.policy == pol].sort_values("repeat")
    return sub["makespan_excl_prefill_s"].to_numpy(dtype=float)


def boot_for(df, other):
    a, s = paired(df, "adaptive"), paired(df, other)
    pt, lo, hi, dist = stats.bootstrap_ratio_of_medians_paired(a, s)
    return pt, lo, hi, dist, a, s


pt2, lo2, hi2, dist2, a2, s2 = boot_for(v2, "static_ssd")
pt2i, lo2i, hi2i, dist2i, _, i2 = boot_for(v2, "static_int8")
pt1, lo1, hi1, _, a1, s1 = boot_for(v1, "static_ssd")
stored = boot["v2"]["comparisons"]["static_ssd"]
assert abs(pt2 - stored["median_ratio_of_medians"]) < 1e-9
assert abs(lo2 - stored["bootstrap_paired_95ci"][0]) < 1e-9
assert abs(hi2 - stored["bootstrap_paired_95ci"][1]) < 1e-9
print(f"bootstrap asserts OK: v2 vs SSD point={pt2:.4f} CI=[{lo2:.4f},{hi2:.4f}]")

fig, axes = plt.subplots(2, 2, figsize=FIGSIZE_DOUBLE_TALL)
fig.subplots_adjust(left=0.09, right=0.98, top=0.95, bottom=0.10, hspace=0.60, wspace=0.26)

# A: bootstrap distributions — direct cluster labels, threshold ticks labeled under axis
ax = axes[0, 0]; paper_ax(ax, ygrid=True)
bins = np.linspace(0.4, 2.6, 36)
ax.hist(dist2, bins=bins, color=INK, alpha=0.8)
ax.hist(dist2i, bins=bins, color=AMBER, alpha=0.65)
ymax = ax.get_ylim()[1]
ax.axvline(1.0, color=VERMILION, linestyle="--", linewidth=1.4)
ax.axvline(0.90, color=SLATE, linestyle=":", linewidth=1.4)
ax.text(1.12, ymax * 0.86, "adaptive / SSD", fontsize=11.5, color=INK, fontweight="bold")
ax.text(1.12, ymax * 0.76, "adaptive / INT8", fontsize=11.5, color=AMBER, fontweight="bold")
ax.text(0.90, ymax * 0.97, "0.90", fontsize=11, color=SLATE, ha="center", va="top")
ax.text(1.00, ymax * 0.97, "1.00", fontsize=11, color=VERMILION, ha="center", va="top")
ax.set_xlabel("Bootstrap ratio-of-medians (paired blocks, B=10,000)")
ax.set_ylabel("Resamples")
panel_head(ax, "A", "Bootstrap distributions (n=5 blocks)")

# B: forest plot (direct labels right of CIs)
ax = axes[0, 1]; paper_ax(ax, ygrid=True)
rows = [("v2 adaptive/SSD", pt2, lo2, hi2, INK),
        ("v1 adaptive/SSD", pt1, lo1, hi1, SLATE),
        ("v2 adaptive/INT8", pt2i, lo2i, hi2i, AMBER)]
y = np.arange(len(rows))[::-1]
for yi, (lab, pt, lo, hi, c) in zip(y, rows):
    ax.errorbar(pt, yi, xerr=[[pt - lo], [hi - pt]], fmt="o", color=c,
                ecolor=c, elinewidth=1.6, capsize=4, markersize=6)
    ax.text(hi + 0.04, yi, f"{pt:.3f} [{lo:.3f}, {hi:.3f}]", va="center", fontsize=11)
ax.axvline(1.0, color=VERMILION, linestyle="--", linewidth=1.4)
ax.axvline(0.90, color=SLATE, linestyle=":", linewidth=1.4)
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=11.5)
ax.set_xlabel("Ratio-of-medians (95% paired-bootstrap CI)")
ax.set_xlim(0.45, 2.95)
panel_head(ax, "B", "C1 criterion (≤0.90, CI <1.00)")

# C: paired ratios — direct end labels
ax = axes[1, 0]; paper_ax(ax, ygrid=True)
reps = np.arange(1, 6)
series = [(a2 / s2, INK, "-", "o", "v2 / SSD"), (a2 / i2, AMBER, "--", "P", "v2 / INT8"), (a1 / s1, SLATE, ":", "o", "v1 / SSD")]
for vals, c, ls, mk, lab in series:
    ax.plot(reps, vals, ls, color=c, marker=mk, linewidth=1.7, markersize=6)
    ax.text(5.18, vals[-1], lab, fontsize=11, color=c, va="center")
ax.axhline(1.0, color=VERMILION, linestyle="--", linewidth=1.2)
ax.axhline(0.90, color=SLATE, linestyle=":", linewidth=1.2)
ax.set_xticks(reps); ax.set_xlabel("Repeat block (paired)")
ax.set_ylabel("Makespan ratio (excl. prefill)")
ax.set_xlim(0.8, 6.4)
panel_head(ax, "C", "Paired per-block ratios")

# D: ablation lines — direct end labels
ax = axes[1, 1]; paper_ax(ax, ygrid=True)
for pol, lab in (("adaptive", "adaptive"), ("static_ssd", "static SSD"), ("static_int8", "static INT8")):
    xs, ys = [], []
    for tp in (8, 16, 32, 64):
        vals = abl[(abl.tokens_per_block == tp) & (abl.policy == pol)]["makespan_excl_prefill_s"]
        xs.append(tp); ys.append(float(np.median(vals)))
    st = POLICY_STYLE[pol]
    ax.plot(xs, ys, linestyle=st["linestyle"], marker=st["marker"],
            color=st["color"], linewidth=st["linewidth"], markersize=6)
    dy = {"adaptive": 0.10, "static_ssd": 0.0, "static_int8": -0.14}[pol]
    ax.text(70, ys[-1] + dy, lab, fontsize=11.5, color=st["color"], va="center")
ax.set_xscale("log", base=2)
ax.set_xticks([8, 16, 32, 64]); ax.get_xaxis().set_major_formatter(_ticker.ScalarFormatter())
ax.set_xlim(7, 150)
ax.set_xlabel("Block size (tokens)")
ax.set_ylabel("Median makespan excl. prefill (s)")
panel_head(ax, "D", "Ablation: block size (n=2/cell)")

man = export.save_figure(fig, "fig06_statistical_evidence", {
    "stats_method": "paired-block bootstrap ratio-of-medians, B=10000, seed 20261212, percentile 95% CI; Wilcoxon exact secondary (see bootstrap_c1.json)",
    "data_availability": "DATA AVAILABLE (H v1/v2 + bootstrap + ablations complete)",
    "n": "5 paired repeat blocks (H v1/v2); ablations n=2 per cell",
    "assertions": "recomputed bootstrap CI equals bootstrap_c1.json to <1e-9",
})
plt.close(fig)
print("saved fig06")
