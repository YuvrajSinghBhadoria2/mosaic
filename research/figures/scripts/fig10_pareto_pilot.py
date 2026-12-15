"""Fig10 Pareto pilot (matplotlib, warm editorial palette).

Data STRICTLY from benchmarks/results/workload_exp03b_20261215_075426.csv
(macOS EXP-03b historical-scale C1 reproduction, 35 reps, all token-exact).
Panel A only: the earlier pilot's Panel B (budget sweep) is not in this CSV.
Output: research/figures/final/premium/fig10_pareto.png (300 DPI).
Original research/figures/final/png/fig10_pareto.png untouched.
"""
import csv, pathlib, statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "benchmarks" / "results" / "workload_exp03b_20261215_075426.csv"
OUT = ROOT / "research" / "figures" / "final" / "premium" / "fig10_pareto.png"
OUT.parent.mkdir(parents=True, exist_ok=True)

BG, INK, SUB, GRID, BASELINE, ACCENT = "#FAF9F6", "#191918", "#5E5D59", "#E6E4DD", "#B4B1A9", "#C85A32"

rows = list(csv.DictReader(open(SRC)))
med = {}
for pol in ["ram_only", "static_zlib", "static_fp16", "static_int8", "adaptive", "static_ssd", "static_recompute"]:
    ms = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == pol]
    wb = [float(r["ssd_bytes_written"]) / 1e6 for r in rows if r["policy"] == pol]
    med[pol] = (statistics.median(wb), statistics.median(ms))
    print(f"{pol:18s} x={med[pol][0]:7.2f} MB  y={med[pol][1]:6.3f} s  (n={len(ms)})")
print(f"source: {SRC.relative_to(ROOT)}")

# label, marker, color, manual (text_x_MB, text_y_s), visual x-jitter (MB, x=0 stack only)
SPEC = [
    ("RAM only",          "ram_only",         "o", SUB,    (12, 2.6), -2.6),
    ("FP16 (lossy)",      "static_fp16",      "D", ACCENT, (12, 5.4),  0.0),
    ("INT8 (lossy)",      "static_int8",      "+", ACCENT, (12, 8.2),  2.6),
    ("static Zlib",       "static_zlib",      "^", SUB,    (12, 11.0), 0.0),
    ("adaptive",          "adaptive",         "*", INK,    (55, 5.1),  0.0),
    ("static SSD",        "static_ssd",       "s", SUB,    (63, 7.6),  0.0),
    ("recompute",         "static_recompute", "X", ACCENT, (7, 28.3),  0.0),
]

fig, ax = plt.subplots(figsize=(8.2, 6.4))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)
for name, pol, marker, color, (tx, ty), xj in SPEC:
    x, y = med[pol]
    ax.scatter([x + xj], [y], marker=marker, s=320 if marker == "*" else 170,
               color=color, zorder=5, linewidths=1.6 if marker in "+X" else 0.8,
               edgecolors=color)
    ax.annotate(f"{name} {y:.1f}s", xy=(x + xj, y), xytext=(tx, ty), fontsize=12.5,
                color=color, va="center", ha="left", linespacing=1.2,
                arrowprops=dict(arrowstyle="-", color=BASELINE, lw=0.9,
                                shrinkA=2, shrinkB=4), zorder=4)

ax.set_title("Adaptive cuts SSD writes and makespan", loc="left",
               fontweight="bold", fontsize=16, color=INK, pad=12)
ax.set_xlim(-6, 108)
ax.set_ylim(-0.6, 34)
ax.set_xlabel("Median SSD bytes written (MB)", fontsize=13, color=SUB)
ax.set_ylabel("Median makespan excl. prefill (s)", fontsize=13, color=SUB)
ax.grid(axis="y", color=GRID, lw=0.9)
ax.set_axisbelow(True)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
for side in ("left", "bottom"):
    ax.spines[side].set_color(BASELINE)
    ax.spines[side].set_linewidth(1.1)
ax.tick_params(colors=SUB, labelsize=11.5, length=0)
fig.tight_layout()
fig.savefig(OUT, dpi=300, facecolor=BG)
print(f"wrote {OUT.relative_to(ROOT)}")
