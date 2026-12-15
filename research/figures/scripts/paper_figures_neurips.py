"""NeurIPS paper figure suite (vector PDFs) regenerated from raw artifacts.

Style: white ground, Times serif matched to the NeurIPS body, hairline axes,
light gridlines, direct labels (no legend boxes, no in-figure headlines --
claims live in captions), one burnt-orange accent for the focal series.
Every value is recomputed from benchmarks/results CSV/JSON artifacts and
asserted against the numbers printed in research/paper_rebuild/main_neurips.tex
(Table 1 and Sec. 6). Outputs:
  research/figures/paper/fig_{c1_forest,exp03_detail,crossover,pareto,
  residuals,pressure,system}.pdf (+ PNG previews at 300 dpi)
"""
from __future__ import annotations
import csv, json, pathlib, random, statistics, hashlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / "benchmarks" / "results"
OUT = ROOT / "research" / "figures" / "paper"
OUT.mkdir(parents=True, exist_ok=True)

INK = "#1A1A18"
SUB = "#5E5D59"
FAINT = "#8A867E"
GRID = "#E9E6DE"
AXIS = "#C9C5BB"
ACCENT = "#C85A32"
GRAY_T = "#B9B5AA"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size": 8.5,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "axes.labelcolor": INK,
    "xtick.color": SUB, "ytick.color": SUB,
    "xtick.labelsize": 8, "ytick.labelsize": 8,
    "text.color": INK,
    "pdf.fonttype": 42, "svg.fonttype": "none",
    "savefig.facecolor": "white",
})

def style_ax(ax, ygrid=True, xgrid=False):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(length=3, width=0.7, color=AXIS, pad=4)
    if ygrid:
        ax.grid(axis="y", color=GRID, lw=0.8)
    if xgrid:
        ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    return ax

def panel(ax, letter, title):
    ax.set_title(f"{letter}   {title}", loc="left", fontsize=9.5,
                 fontweight="bold", color=INK, pad=7)
    return ax

def save(fig, stem):
    fig.savefig(OUT / f"{stem}.pdf")
    fig.savefig(OUT / f"{stem}.png", dpi=300)
    plt.close(fig)
    print("saved", stem)

def load_csv(path):
    rows = list(csv.DictReader(open(path)))
    pols = {r["policy"] for r in rows}
    assert len(rows) == 35, (path, len(rows))
    assert pols == {"ram_only", "static_ssd", "static_zlib", "static_fp16",
                    "static_int8", "static_recompute", "adaptive"}, (path, pols)
    assert all(int(r["match0"]) == 32 and int(r["match1"]) == 32 for r in rows), path
    return rows

def med(rows, pol, col="makespan_excl_prefill_s"):
    v = [float(r[col]) for r in rows if r["policy"] == pol]
    return statistics.median(v), min(v), max(v)

def boot_ci(rows, a="adaptive", b="static_ssd", B=10000, seed=20261212):
    A = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == a]
    Bv = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == b]
    n = min(len(A), len(Bv)); A, Bv = A[:n], Bv[:n]
    rng = random.Random(seed); rs = []
    for _ in range(B):
        ia = [rng.randrange(n) for _ in range(n)]
        rs.append(statistics.median([A[i] for i in ia]) / statistics.median([Bv[i] for i in ia]))
    rs.sort()
    return rs[int(0.025 * B)], rs[int(0.975 * B)]

# ---------------------------------------------------------------- C1 forest
RUNS = [
    # label, csv, expected ratio, expected CI, style
    ("EXP-03b macOS · 278/242", RES / "workload_exp03b_20261215_075426.csv", 0.599, (0.589, 0.674), "fresh"),
    ("EXP-03 macOS · 3336/2904", RES / "workload_shift_20261215_045733.csv", 0.592, (0.473, 0.644), "fresh"),
    ("Linux native-fs", RES / "workload_linux_exp03bn_20261215_041820.csv", 0.557, (0.543, 0.604), "fresh"),
    ("Historical v2 (pre-fix)", RES / "workload_shift_v2_20261212_170718.csv", 0.804, (0.646, 0.952), "hist"),
    ("Linux virtiofs (superseded)", RES / "workload_linux_exp03b_20261215_040805.csv", 0.571, (0.430, 0.708), "hist"),
    ("1.7B scale check", RES / "workload_17b_full_20261215_140002.csv", 0.931, (0.895, 0.949), "scale"),
]
forest = []
for lab, p, er, eci, sty in RUNS:
    rows = load_csv(p)
    r = med(rows, "adaptive")[0] / med(rows, "static_ssd")[0]
    lo, hi = boot_ci(rows)
    assert abs(r - er) < 0.002, (lab, r, er)
    assert abs(lo - eci[0]) < 0.002 and abs(hi - eci[1]) < 0.002, (lab, (lo, hi), eci)
    forest.append((lab, r, lo, hi, sty))
    print(f"C1 {lab:42s} {r:.3f} [{lo:.3f}, {hi:.3f}]")

fig, ax = plt.subplots(figsize=(5.3, 2.75))
fig.subplots_adjust(left=0.372, right=0.975, top=0.90, bottom=0.17)
y = list(range(len(forest)))[::-1]
for yi, (lab, r, lo, hi, sty) in zip(y, forest):
    if sty == "fresh":
        c, mk, ms = INK, "o", 44
    elif sty == "hist":
        c, mk, ms = FAINT, "o", 38
    else:
        c, mk, ms = ACCENT, "D", 48
    ax.plot([lo, hi], [yi, yi], color=c, lw=1.6 if sty != "hist" else 1.2,
            solid_capstyle="round", zorder=3)
    ax.scatter([r], [yi], s=ms, marker=mk, facecolor=c if sty != "scale" else "white",
               edgecolor=c, linewidths=1.4, zorder=4)
    ax.text(hi + 0.022, yi, f"{r:.3f} [{lo:.3f}, {hi:.3f}]", va="center", fontsize=8, color=SUB,
            bbox=dict(facecolor="white", edgecolor="none", pad=1.4), zorder=6)
ax.axvline(0.90, color=INK, ls=(0, (4, 2)), lw=1.1, zorder=1)
ax.axvline(1.0, color=GRAY_T, ls=(0, (1.5, 2)), lw=1.1, zorder=1)
ax.text(0.895, len(forest) - 0.32, "C1 PASS ≤0.90× ", ha="right", va="center", fontsize=8, color=INK)
ax.text(1.005, len(forest) - 0.32, " parity", ha="left", va="center", fontsize=8, color=FAINT)
ax.set_yticks(y); ax.set_yticklabels([f[0] for f in forest], fontsize=8.5)
for t, (_, _, _, _, sty) in zip(ax.get_yticklabels(), forest):
    if sty == "hist": t.set_color(FAINT)
ax.set_xlim(0.38, 1.30); ax.set_ylim(-0.55, len(forest) - 0.02)
ax.set_xticks([0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2])
ax.set_xlabel("Adaptive / static-SSD median makespan ratio (paired-bootstrap 95% CI)", fontsize=8.5)
style_ax(ax, ygrid=False, xgrid=True)
ax.tick_params(axis="y", length=0)
ax.set_title("C1 lossless leg by run", loc="left", fontsize=10, fontweight="bold", color=INK, pad=8)
save(fig, "fig_c1_forest")

# ------------------------------------------------------------- EXP-03 detail
fresh_p = RES / "workload_exp03b_20261215_075426.csv"
hist_p = RES / "workload_shift_v2_20261212_170718.csv"
fj = json.loads((RES / "workload_exp03b_20261215_075426.json").read_text())
assert fj["prompt_tokens"] == [278, 242]
fr, hr = load_csv(fresh_p), load_csv(hist_p)
POLS = ["ram_only", "static_fp16", "static_int8", "adaptive", "static_zlib", "static_ssd", "static_recompute"]
PLAB = {"ram_only": "RAM-only†", "static_fp16": "FP16 (lossy)", "static_int8": "INT8 (lossy)",
        "adaptive": "Adaptive (MOSAIC)", "static_zlib": "Zlib", "static_ssd": "Static SSD",
        "static_recompute": "Recompute"}
fm_ = {p: med(fr, p) for p in POLS}; hm_ = {p: med(hr, p)[0] for p in POLS}
sw = {}
for p in POLS:
    rr = [r for r in fr if r["policy"] == p]
    sw[p] = [statistics.mean(float(r[k]) for r in rr) for k in
             ("switch_snapshot_s", "switch_place_s", "switch_restore_s")]

fig, (a1, a2) = plt.subplots(2, 1, figsize=(5.3, 3.55), gridspec_kw={"hspace": 0.62})
fig.subplots_adjust(left=0.205, right=0.975, top=0.93, bottom=0.10)
yy = list(range(len(POLS)))  # ascending fresh median -> bottom-to-top order
for yi, p in zip(yy, POLS):
    f0, f1, f2 = fm_[p]
    axc = ACCENT if p == "adaptive" else (INK if p == "static_ssd" else FAINT)
    a1.plot([f1, f2], [yi, yi], color=axc, lw=1.4, solid_capstyle="round", zorder=3)
    a1.scatter([hm_[p]], [yi], s=52, marker="o", facecolor="white", edgecolor=FAINT, linewidths=1.2, zorder=4)
    a1.scatter([f0], [yi], s=58, marker="o", facecolor=ACCENT if p == "adaptive" else INK,
               edgecolor="white", linewidths=0.7, zorder=5)
    a1.text(f0, yi - 0.42, f"{f0:.2f} s", ha="center", va="center", fontsize=7.8,
            color=INK if p in ("adaptive", "static_ssd") else SUB)
a1.set_yticks(yy); a1.set_yticklabels([PLAB[p] for p in POLS], fontsize=8.5)
a1.tick_params(axis="y", length=0)
a1.set_xscale("log"); a1.set_xlim(0.75, 95)
a1.set_xticks([1, 2, 5, 10, 20, 50]); a1.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
a1.set_xlabel("Makespan excl. prefill (s, log scale; median, min–max whisker)", fontsize=8.5)
a1.set_ylim(-0.62, len(POLS) - 0.38)
# inline identification (no legend box)
a1.text(0.985, 0.06, "● fresh EXP-03b   ○ historical v2", transform=a1.transAxes,
        fontsize=8, color=SUB, ha="right")
style_ax(a1, ygrid=False, xgrid=True)
panel(a1, "A", "Makespan by policy (278/242-token prompts)")

SEG = [("#D8D4C9", "snapshot", INK), ("#8A867E", "place", "white"), ("#2B2A27", "restore", "white")]
for yi, p in zip(yy, POLS):
    vals = sw[p]; tot = sum(vals); left = 0.0
    for v, (c, lab, tc) in zip(vals, SEG):
        sh = v / tot * 100
        a2.barh(yi, sh, left=left, height=0.62, color=c, edgecolor="white", linewidth=0.8)
        if sh >= 13:
            a2.text(left + sh / 2, yi, lab, ha="center", va="center", fontsize=7.8, color=tc)
        left += sh
    a2.text(101.5, yi, f"{tot:.2f} s", va="center", fontsize=7.8, color=SUB)
a2.set_yticks(yy); a2.set_yticklabels([PLAB[p] for p in POLS], fontsize=8.5)
a2.tick_params(axis="y", length=0)
a2.set_xlim(0, 118); a2.set_xticks([0, 25, 50, 75, 100])
a2.set_xlabel("Share of switch time (%; total at right)", fontsize=8.5)
style_ax(a2, ygrid=False, xgrid=True)
panel(a2, "B", "Where switch time goes (means over repeats)")
save(fig, "fig_exp03_detail")

# ---------------------------------------------------------------- crossover
import numpy as np
g2 = {}
with open(RES / "exp_g2_20261212_213540.csv") as fh:
    for r in csv.DictReader(fh):
        g2.setdefault(r["method"], []).append((int(r["prefix_len"]), float(r["restore_s_median"])))
for k in g2: g2[k].sort()
Ls = [64, 128, 256, 512, 1024, 2048]
for m, s in g2.items(): assert [x[0] for x in s] == Ls, m
ratio = [r[1] / s[1] for r, s in zip(g2["recompute"], g2["ssd_warm"])]
assert abs(min(ratio) - 54.2) < 0.6 and abs(max(ratio) - 190.0) < 0.6, ratio

fig, (b1, b2) = plt.subplots(1, 2, figsize=(5.3, 2.55), gridspec_kw={"width_ratios": [1.35, 1]})
fig.subplots_adjust(left=0.085, right=0.975, top=0.885, bottom=0.175, wspace=0.30)
SER = [("ssd_warm", ACCENT, "-", "o", "SSD restore", 0.30),
       ("ssd_direct", "#6F6C64", "--", "s", "SSD direct", 0.88),
       ("fp16_ram", "#A39E93", "--", "v", "FP16", 0.085),
       ("int8_ram", "#6F6C64", ":", "P", "INT8", 0.032),
       ("recompute", INK, ":", "x", "Replay", None)]
for m, c, ls, mk, lab, ly in SER:
    xs = [x[0] for x in g2[m]]; ys = [x[1] for x in g2[m]]
    b1.plot(xs, ys, ls, color=c, marker=mk, markersize=5, linewidth=1.7, zorder=3 - (m == "recompute"))
    b1.text(2220, ly if ly is not None else ys[-1] * 1.45, lab, fontsize=8.2,
            color=INK if m in ("ssd_warm", "recompute") else SUB, va="center")
b1.set_xscale("log"); b1.set_yscale("log")
b1.set_xticks(Ls); b1.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
b1.tick_params(which="minor", length=2)
b1.set_xlim(45, 5200); b1.set_ylim(0.0012, 300)
b1.set_xlabel("Prefix length $L$ (tokens)", fontsize=8.5)
b1.set_ylabel("Restore / replay time (s, log)", fontsize=8.5)
style_ax(b1, ygrid=True)
panel(b1, "A", "Restore and replay times")

b2.bar(range(len(Ls)), ratio, color=ACCENT, width=0.62, zorder=3)
for i, r in enumerate(ratio):
    b2.text(i, r + 5, f"{r:.0f}×", ha="center", fontsize=8, color=INK)
b2.axhline(1.0, color=INK, ls=(0, (4, 2)), lw=1.0)
b2.text(5.42, 10, "parity (1×)", fontsize=7.8, color=SUB, ha="right",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
b2.set_xticks(range(len(Ls))); b2.set_xticklabels([str(x) for x in Ls], fontsize=8)
b2.set_ylim(0, 215)
b2.set_xlabel("Prefix length $L$ (tokens)", fontsize=8.5)
b2.set_ylabel("Replay / SSD-restore ratio", fontsize=8.5)
style_ax(b2, ygrid=True)
panel(b2, "B", "Replay penalty")
save(fig, "fig_crossover")

# ------------------------------------------------------------------- Pareto
hv = load_csv(hist_p)
import collections
def medcol(rows, pol, col):
    return statistics.median([float(r[col]) for r in rows if r["policy"] == pol])
rows_h = {}
for p in POLS:
    rows_h[p] = (medcol(hv, p, "makespan_excl_prefill_s"), medcol(hv, p, "ssd_bytes_written") / 1e6)
print("Pareto (excl prefill):", {k: (round(v[0], 2), round(v[1], 1)) for k, v in rows_h.items()})
abl = list(csv.DictReader(open(RES / "ablations_20261212_171733.csv")))
sweep = []
for tf in ("0.15", "0.3", "0.6", "1.0"):
    v = sorted(float(r["makespan_excl_prefill_s"]) for r in abl
               if r.get("tight_frac") and abs(float(r["tight_frac"]) - float(tf)) < 1e-9 and r["policy"] == "adaptive")
    assert len(v) == 2, (tf, v)
    sweep.append((float(tf), statistics.median(v)))

fig, (c1ax, c2ax) = plt.subplots(1, 2, figsize=(5.3, 2.7))
fig.subplots_adjust(left=0.085, right=0.975, top=0.885, bottom=0.175, wspace=0.32)
PSTY = {  # label, color, marker, filled?
    "ram_only": ("RAM-only†", FAINT, "o", True),
    "static_fp16": ("FP16 (lossy)", FAINT, "o", False),
    "static_int8": ("INT8 (lossy)", FAINT, "P", False),
    "static_zlib": ("Zlib", "#6F6C64", "^", True),
    "static_ssd": ("Static SSD", INK, "s", True),
    "static_recompute": ("Recompute", "#6F6C64", "x", True),
    "adaptive": ("Adaptive", ACCENT, "*", True),
}
for p, (lab, c, mk, filled) in PSTY.items():
    yv, x = rows_h[p]  # rows_h stores (makespan, ssd_mb); plot x=ssd_mb, y=makespan
    c1ax.scatter([x], [yv], s=190 if mk == "*" else 85, marker=mk,
                 facecolor=c if filled else "white", edgecolor=INK if not filled else c,
                 linewidths=1.3, zorder=5)
# direct labels; the three zero-write points near 1.5 s get leader lines to spread labels
LABXY = {"static_zlib": (3.0, 6.25), "static_recompute": (3.0, 37.86),
         "adaptive": (52.5, 3.33), "static_ssd": (90.8, 5.9)}
for p, (tx, ty) in LABXY.items():
    ha = "center" if p == "static_ssd" else "left"
    c1ax.text(tx, ty, PSTY[p][0], fontsize=8.2, va="center", ha=ha,
              color=INK if p in ("adaptive", "static_ssd") else SUB)
c1ax.text(90.8, 4.15 * 1.45, "", fontsize=8.2)  # spacer (no-op, keeps axis logic clear)
LEAD = {"static_int8": (6.0, 3.4), "ram_only": (6.0, 2.05), "static_fp16": (6.0, 1.18)}
for p, (tx, ty) in LEAD.items():
    yv, x = rows_h[p]
    c1ax.plot([x + 0.6, tx - 0.8], [yv, ty], color=FAINT, lw=0.9, zorder=2)
    c1ax.text(tx, ty, PSTY[p][0], fontsize=8.2, va="center", color=SUB,
              bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=6)
c1ax.set_yscale("log"); c1ax.set_ylim(1.05, 58); c1ax.set_xlim(-4, 104)
c1ax.set_yticks([1.5, 2, 3, 5, 10, 20, 40]); c1ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
c1ax.set_xlabel("Median SSD bytes written (MB)", fontsize=8.5)
c1ax.set_ylabel("Median makespan excl. prefill (s, log)", fontsize=8.5)
style_ax(c1ax, ygrid=True)
panel(c1ax, "A", "Makespan vs SSD writes (H v2)")

xs = [s[0] for s in sweep]; ys = [s[1] for s in sweep]
c2ax.plot(xs, ys, "-", color=ACCENT, marker="*", markersize=9, linewidth=1.8, zorder=3)
for x, yv in sweep:
    c2ax.text(x, yv + 0.075, f"{yv:.2f} s", ha="center", fontsize=8, color=INK)
c2ax.set_xlim(0.08, 1.08); c2ax.set_ylim(0.65, 1.75)
c2ax.set_xticks([0.15, 0.3, 0.6, 1.0])
c2ax.set_xlabel("Tight-phase budget fraction", fontsize=8.5)
c2ax.set_ylabel("Median makespan excl. prefill (s)", fontsize=8.5)
style_ax(c2ax, ygrid=True)
panel(c2ax, "B", "Adaptive budget sweep (n=2/cell)")
save(fig, "fig_pareto")

# ---------------------------------------------------------------- residuals
J = json.loads((RES / "exp_j_20261212_180745.json").read_text())
V3 = json.loads((RES / "exp_j_v3_20261213_122347.json").read_text())["metrics_v3"]
cells = J["heldout_cells"]; assert len(cells) == 19
OPS = {"ssd": (INK, "s"), "int8": (ACCENT, "P"), "fp16": ("#6F6C64", "o"),
       "zlib": ("#6F6C64", "^"), "recompute": (INK, "x")}
ANCH = {"ssd": (11, 8), "int8": (-28, 15), "fp16": (11, -14), "zlib": (11, 3), "recompute": (9, -3)}
fig, (d1, d2) = plt.subplots(1, 2, figsize=(5.3, 2.75))
fig.subplots_adjust(left=0.09, right=0.975, top=0.885, bottom=0.175, wspace=0.34)
allv = [c["actual_s"] for c in cells] + [c["pred_s"] for c in cells]
mn, mx = min(allv) * 0.55, max(allv) * 1.45
for f, ls, lw in [(1.0, "--", 1.2), (0.8, ":", 1.0), (1.25, ":", 1.0)]:
    d1.plot([mn, mx], [mn * f, mx * f], color=FAINT if f != 1.0 else "#6F6C64",
            ls=ls, lw=lw, zorder=1)
d1.text(0.96, 0.08, "parity", transform=d1.transAxes, fontsize=8, color=SUB, ha="right")
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    d1.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=62, marker=mk,
               facecolor=c, edgecolor="white", linewidths=0.6, zorder=5)
    mxm = statistics.median([x["actual_s"] for x in cs]); mym = statistics.median([x["pred_s"] for x in cs])
    dx, dy = ANCH[op]
    d1.annotate(op, (mxm, mym), textcoords="offset points", xytext=(dx, dy),
                fontsize=8.3, color=c if op == "int8" else INK, va="center", zorder=6)
d1.set_xscale("log"); d1.set_yscale("log"); d1.set_xlim(mn, mx); d1.set_ylim(mn * 0.8, mx)
d1.set_xlabel("Actual restore time (s, log)", fontsize=8.5)
d1.set_ylabel("Predicted restore time (s, log)", fontsize=8.5)
style_ax(d1, ygrid=True)
panel(d1, "A", "Held-out parity (19 cells)")

order = sorted(J["metrics"], key=lambda o: -J["metrics"][o]["MAPE_pct"])
for i, op in enumerate(order):
    v1 = J["metrics"][op]["MAPE_pct"]
    c = ACCENT if op == "int8" else INK
    d2.scatter([v1], [i], s=78, marker="o", facecolor=c, edgecolor="white", linewidths=0.7, zorder=5)
    if op == "ssd":
        d2.text(v1, i - 0.42, f"{v1:.1f}", ha="center", va="top", fontsize=8, color=INK)
    elif op == "int8":
        d2.text(v1 - 1.1, i, f"{v1:.1f}", ha="right", va="center", fontsize=8, color=INK,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=6)
    else:
        d2.text(v1 + 1.5, i, f"{v1:.1f}", va="center", fontsize=8, color=INK)
    v3 = V3.get(op, {}).get("MAPE_pct_v3")
    if v3 is not None:
        d2.plot([v1, v3], [i, i], color=GRAY_T, lw=1.1, zorder=2)
        d2.scatter([v3], [i], s=85, marker="x", color=FAINT, linewidths=1.4, zorder=5)
d2.axvline(20, color=INK, ls=(0, (4, 2)), lw=1.1, zorder=1)
d2.text(20.8, 1.05, "C8 limit 20%", ha="center", va="center", fontsize=8, color=INK, rotation=90,
        bbox=dict(facecolor="white", edgecolor="none", pad=1.2), zorder=6)
d2.text(0.98, 0.97, "● v1 frozen   × v3 refit", transform=d2.transAxes, fontsize=8, color=SUB, ha="right", va="top")
d2.set_yticks(range(len(order))); d2.set_yticklabels(order, fontsize=8.7)
d2.tick_params(axis="y", length=0)
d2.set_xlim(0, 31); d2.set_ylim(-0.55, len(order) - 0.45)
d2.set_xlabel("Held-out MAPE (%)", fontsize=8.5)
style_ax(d2, ygrid=False, xgrid=True)
panel(d2, "B", "MAPE by operation (C8 FAIL)")
save(fig, "fig_residuals")

# ------------------------------------------------------------------ pressure
dp = json.loads((RES / "live_pressure_demo_20261215_140738.json").read_text())
steps = dp["steps"]
assert [(s["pressure_level"], s["demoted"], s["token_exact"]) for s in steps] == \
       [(0.0, 0, True), (0.35, 728, True), (0.7, 1542, True)]
fig, e1 = plt.subplots(figsize=(4.7, 2.3))
fig.subplots_adjust(left=0.13, right=0.88, top=0.86, bottom=0.19)
xs = [0, 1, 2]
e1.bar(xs, [s["demoted"] for s in steps], color=ACCENT, width=0.52, zorder=3)
for x, s in zip(xs, steps):
    e1.text(x, s["demoted"] + 55, f"{s['demoted']:,}", ha="center", fontsize=9,
            fontweight="bold", color=INK)
e1.set_xticks(xs); e1.set_xticklabels(["0%", "35%", "70%"], fontsize=9)
e1.set_xlim(-0.55, 2.55); e1.set_ylim(0, 1900)
e1.set_ylabel("Blocks demoted per request", fontsize=8.5)
e1.set_xlabel("External RAM pressure (squeezer level)", fontsize=8.5)
style_ax(e1, ygrid=True)
e2 = e1.twinx()
bud = [s["budget_frac"] * 100 for s in steps]
e2.plot(xs, bud, "-", color=INK, marker="o", markersize=5, linewidth=1.6, zorder=5,
        markerfacecolor="white", markeredgewidth=1.6)
for x, b in zip(xs, bud):
    if x < 2:
        e2.text(x + 0.07, b + 1.0, f"{b:.0f}%", fontsize=8.5, color=INK, va="center")
    else:
        e2.text(x - 0.10, b, f"{b:.0f}%", fontsize=8.5, color="white", va="center", ha="right",
                fontweight="bold")
e2.set_ylim(0, 115); e2.set_ylabel("Accounted budget remaining (%)", fontsize=8.5)
e2.spines["top"].set_visible(False); e2.spines["right"].set_color(AXIS)
e2.tick_params(length=3, width=0.7, color=AXIS, labelsize=8)
e1.set_title("Live pressure drives demotion", loc="left", fontsize=10, fontweight="bold", color=INK, pad=8)
save(fig, "fig_pressure")

# --------------------------------------------------------------- schematic
fig, ax = plt.subplots(figsize=(5.3, 2.15))
fig.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
ax.set_xlim(0, 530); ax.set_ylim(0, 222); ax.axis("off")

def box(x, y, w, h, title, sub="", edge=INK, fill="white", tc=INK, ts=9, ss=7.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=5",
                                facecolor=fill, edgecolor=edge, linewidth=1.1))
    if sub:
        ax.text(x + w / 2, y + h / 2 + 7, title, ha="center", va="center", fontsize=ts,
                fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h / 2 - 9, sub, ha="center", va="center", fontsize=ss, color=SUB if tc == INK else tc)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=ts,
                fontweight="bold", color=tc)

def arrow(x1, y1, x2, y2, color=INK, style="-", lw=1.2, rad=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11,
                                 color=color, linewidth=lw, linestyle=style,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1))

MY = 150; MH = 46
box(6, MY, 104, MH, "Decode engine", "Torchless · llama.cpp", edge=FAINT)
box(132, MY, 96, MH, "KV blocks", "(seq, layer, block)", edge=FAINT)
box(250, MY, 118, MH, "BlockManager", "4 tiers · 4 codecs")
box(392, MY, 132, MH, "Adaptive controller", "argmin predicted restore cost", edge=ACCENT)
arrow(110, MY + 23, 132, MY + 23); arrow(228, MY + 23, 250, MY + 23); arrow(368, MY + 23, 392, MY + 23)
# tier strip under BlockManager
segs = [("RAM", "#EDEBE4", INK), ("Zlib", "#D8D4C9", INK), ("SSD", "#8A867E", "white"), ("Drop", "#2B2A27", "white")]
tw, tx = 118 / 4, 250
for i, (lab, fc, tc) in enumerate(segs):
    ax.add_patch(Rectangle((tx + i * tw, 108), tw, 26, facecolor=fc, edgecolor="white", linewidth=1.2))
    ax.text(tx + (i + 0.5) * tw, 121, lab, ha="center", va="center", fontsize=7.8, color=tc,
            fontweight="bold" if lab in ("SSD", "Drop") else "normal")
ax.text(tx + tw * 2, 141, "tiers (dropped = valid-prefix replay)", ha="center", fontsize=7.6, color=SUB, style="italic")
# control loop: controller -> BlockManager (demote/restore), top return path
arrow(458, MY + MH, 330, MY + MH + 3, color=ACCENT, lw=1.3)
ax.text(394, MY + MH + 10, "demote / restore", ha="center", fontsize=7.6, color=ACCENT, style="italic")
# EMA estimator + budget, bottom row
box(250, 18, 150, 40, "EMA cost model", "measured rates + overheads", edge=ACCENT)
box(412, 18, 112, 40, "Accounted budget", "hard RAM cap", edge=INK)
arrow(309, 108, 309, 60, color=INK)          # BM -> EMA (counters, down)
arrow(330, 58, 330, 106, color=FAINT)       # EMA -> BM (up, offset)
ax.text(316, 84, "counters", fontsize=7.4, color=SUB, style="italic", va="center")
arrow(468, 58, 468, MY - 2, color=INK)
ax.text(474, 84, "budget", fontsize=7.4, color=SUB, style="italic", va="center")
# decode input from left blocks label
ax.text(180, MY + MH + 10, "byte-exact copy-out / copy-in (llama.cpp patch)", ha="center",
        fontsize=7.4, color=SUB, style="italic")
save(fig, "fig_system")

# manifest with hashes
man = {"generator": "research/figures/scripts/paper_figures_neurips.py",
       "style": "white ground, Times serif, ink/gray + #C85A32 accent, vector PDF",
       "sources": {}}
for p in [RES / "workload_exp03b_20261215_075426.csv", RES / "workload_shift_20261215_045733.csv",
          RES / "workload_linux_exp03bn_20261215_041820.csv", RES / "workload_linux_exp03b_20261215_040805.csv",
          RES / "workload_shift_v2_20261212_170718.csv", RES / "workload_17b_full_20261215_140002.csv",
          RES / "exp_g2_20261212_213540.csv", RES / "ablations_20261212_171733.csv",
          RES / "exp_j_20261212_180745.json", RES / "exp_j_v3_20261213_122347.json",
          RES / "live_pressure_demo_20261215_140738.json"]:
    man["sources"][str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
(OUT / "manifest.json").write_text(json.dumps(man, indent=2))
print("manifest written")
