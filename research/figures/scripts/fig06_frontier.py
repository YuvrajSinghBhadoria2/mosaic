"""Fig 6 FRONTIER — statistical evidence for C1. Data/logic identical to
fig06_statistical_evidence.py (paired bootstrap recomputed + asserted);
rendering only."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import matplotlib.ticker as _ticker
import numpy as np
from mosaicfig import data, stats
from premium_style import (BG, INK, SUB, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK,
                           CHARCOAL, apply_frontier_style, style_axes, add_headline)


def leader(ax, xy, text, xytext, color=INK, fontsize=12, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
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

fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.0))
fig.subplots_adjust(left=0.075, right=0.96, top=0.83, bottom=0.09, wspace=0.34, hspace=0.46)
add_headline(fig, "Bootstrap confirms the lossless criterion")

# A: bootstrap distributions
ax = axes[0, 0]
style_axes(ax, "A  Bootstrap distributions", ylabel="Resamples")
bins = np.linspace(0.4, 2.6, 36)
ax.hist(dist2, bins=bins, color=ACCENT, alpha=0.85, zorder=3)
ax.hist(dist2i, bins=bins, color=GRAY_MID, alpha=0.65, zorder=3)
ymax = ax.get_ylim()[1]
ax.axvline(1.0, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=4)
ax.axvline(0.90, color=GRAY_MID, linestyle=":", linewidth=1.4, zorder=4)
ax.text(1.12, ymax * 0.88, "adaptive / SSD", fontsize=12, color=ACCENT, fontweight="bold", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.text(1.12, ymax * 0.76, "adaptive / INT8", fontsize=12, color=GRAY_DARK, fontweight="bold", zorder=4,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
ax.set_xlabel("Bootstrap ratio-of-medians (paired blocks)", fontsize=11.5)

# B: forest plot — name labels only, no numeric repetition
ax = axes[0, 1]
style_axes(ax, "B  C1 criterion, paired bootstrap", ylabel="")
rows = [("v2 adaptive / SSD", pt2, lo2, hi2, ACCENT),
        ("v1 adaptive / SSD", pt1, lo1, hi1, GRAY_MID),
        ("v2 adaptive / INT8", pt2i, lo2i, hi2i, GRAY_DARK)]
y = np.arange(len(rows))[::-1]
for yi, (lab, pt, lo, hi, c) in zip(y, rows):
    ax.errorbar(pt, yi, xerr=[[pt - lo], [hi - pt]], fmt="o", color=c,
                ecolor=c, elinewidth=1.8, capsize=4, markersize=7, zorder=3)
ax.axvline(1.0, color=GRAY_DARK, linestyle="--", linewidth=1.4, zorder=2)
ax.axvline(0.90, color=GRAY_MID, linestyle=":", linewidth=1.4, zorder=2)
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=12)
ax.set_xlabel("Ratio-of-medians (95% paired-bootstrap CI)", fontsize=11.5)
ax.set_xlim(0.45, 2.95)

# C: paired per-block ratios — end labels
ax = axes[1, 0]
style_axes(ax, "C  Paired per-block ratios", ylabel="Makespan ratio (excl. prefill)")
reps = np.arange(1, 6)
series = [(a2 / s2, ACCENT, "-", "o", "v2 / SSD"), (a2 / i2, GRAY_DARK, "--", "P", "v2 / INT8"),
          (a1 / s1, GRAY_MID, ":", "o", "v1 / SSD")]
for vals, c, ls, mk, lab in series:
    ax.plot(reps, vals, ls, color=c, marker=mk, linewidth=2.0, markersize=7, zorder=3)
    leader(ax, (5, vals[-1]), lab, (5.18, vals[-1]), color=c, fontsize=12)
ax.axhline(1.0, color=GRAY_DARK, linestyle="--", linewidth=1.2, zorder=2)
ax.axhline(0.90, color=GRAY_MID, linestyle=":", linewidth=1.2, zorder=2)
ax.set_xticks(reps); ax.set_xlabel("Repeat block (paired)", fontsize=11.5)
ax.set_xlim(0.8, 6.6)

# D: ablation block size — end labels
ax = axes[1, 1]
style_axes(ax, "D  Ablation, block size", ylabel="Median makespan excl. prefill (s)")
for pol, lab, c, ls, mk in (("adaptive", "adaptive", ACCENT, "-", "*"),
                            ("static_ssd", "static SSD", CHARCOAL, "--", "s"),
                            ("static_int8", "static INT8", GRAY_DARK, ":", "P")):
    xs, ys = [], []
    for tp in (8, 16, 32, 64):
        vals = abl[(abl.tokens_per_block == tp) & (abl.policy == pol)]["makespan_excl_prefill_s"]
        xs.append(tp); ys.append(float(np.median(vals)))
    ax.plot(xs, ys, linestyle=ls, marker=mk, color=c, linewidth=2.0, markersize=7, zorder=3)
    dy = {"adaptive": 0.10, "static_ssd": 0.0, "static_int8": -0.14}[pol]
    leader(ax, (64, ys[-1] + dy), lab, (72, ys[-1] + dy), color=c, fontsize=12)
ax.set_xscale("log", base=2)
ax.set_xticks([8, 16, 32, 64]); ax.get_xaxis().set_major_formatter(_ticker.ScalarFormatter())
ax.set_xlim(7, 150)
ax.set_xlabel("Block size (tokens)", fontsize=11.5)

fig.savefig("research/figures/final/premium/fig06_statistical_evidence.png")
plt.close(fig)
print("saved fig06 frontier")
