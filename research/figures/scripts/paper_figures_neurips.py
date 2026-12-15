"""NeurIPS paper figure suite v3 — premium reference style at print size.

Reference: research/figures/final/premium_style.py + final/png renders
(warm #FAF9F6 canvas, ink #191918, grays, single #C85A32 accent, bold
claim headline, direct name-only labels, no legend boxes). Executed at
exact final print width (5.5 in = NeurIPS textwidth; pressure 4.4 in at
0.8\\textwidth) and included at scale 1.0, so sizes are true print sizes:
headline 13 pt Arial bold; panel titles 9.5 pt; axis labels 9 pt;
ticks/annotations 8.5 pt. Bottom spine only, no tick marks, light grid.
Every value recomputed from benchmarks/results artifacts and asserted
against the numbers in research/paper_rebuild/main_neurips.tex.

Outputs (vector PDF): research/figures/paper/fig_*.pdf
The system schematic (Fig. 1) is drawn in TikZ inside main_neurips.tex so it
shares the document fonts and a strict node grid; it is not generated here.
"""
from __future__ import annotations
import csv, json, pathlib, random, statistics, hashlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / "benchmarks" / "results"
OUT = ROOT / "research" / "figures" / "paper"
OUT.mkdir(parents=True, exist_ok=True)

BG = "#FAF9F6"; INK = "#191918"; HEADER = "#2B2A27"; SUB = "#5E5D59"
FAINT = "#8A867E"; LIGHT = "#C4C0B2"; GRID = "#E6E4DD"; AXIS = "#D5D1C8"
ACCENT = "#C85A32"; MID = "#6F6C64"

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 9.5,
    "axes.labelsize": 9.5,
    "axes.labelcolor": SUB,
    "xtick.labelsize": 9, "ytick.labelsize": 9,
    "text.color": INK,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.85,
    "xtick.color": SUB, "ytick.color": SUB,
    "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.minor.size": 0, "ytick.minor.size": 0,
    "pdf.fonttype": 42,
})
FS_ANN = 9.0   # all direct annotations / value labels
FS_PANEL = 10  # panel titles (premium_style: regular weight, header color)

def style_ax(ax, ygrid=False, xgrid=False):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.set_facecolor(BG)
    ax.tick_params(which="major", length=0, pad=5)
    ax.tick_params(which="minor", length=0)
    if ygrid: ax.grid(axis="y", color=GRID, lw=0.65)
    if xgrid: ax.grid(axis="x", color=GRID, lw=0.65)
    ax.set_axisbelow(True)
    return ax

def panel(ax, letter, title):
    ax.set_title(f"{letter}  {title}", loc="left", fontsize=FS_PANEL,
                 fontweight="normal", color=HEADER, pad=8)
    return ax

def headline(fig, text):
    fig.text(0.075, 0.95, text, fontfamily=["Arial", "Helvetica Neue", "DejaVu Sans"],
             fontsize=14, fontweight="bold", color=INK, va="center", ha="left")
    return fig

def save(fig, stem):
    fig.savefig(OUT / f"{stem}.pdf")
    plt.close(fig)
    print("saved", stem)

def load_csv(path):
    rows = list(csv.DictReader(open(path)))
    assert len(rows) == 35, (path, len(rows))
    assert {r["policy"] for r in rows} == {"ram_only", "static_ssd", "static_zlib",
        "static_fp16", "static_int8", "static_recompute", "adaptive"}, path
    assert all(int(r["match0"]) == 32 and int(r["match1"]) == 32 for r in rows), path
    return rows

def med(rows, pol, col="makespan_excl_prefill_s"):
    v = [float(r[col]) for r in rows if r["policy"] == pol]
    return statistics.median(v), min(v), max(v)

def boot_ci(rows, B=10000, seed=20261212):
    A = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == "adaptive"]
    Bv = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == "static_ssd"]
    n = min(len(A), len(Bv)); A, Bv = A[:n], Bv[:n]
    rng = random.Random(seed); rs = []
    for _ in range(B):
        ia = [rng.randrange(n) for _ in range(n)]
        rs.append(statistics.median([A[i] for i in ia]) / statistics.median([Bv[i] for i in ia]))
    rs.sort()
    return rs[int(0.025 * B)], rs[int(0.975 * B)]

# ------------------------------------------------------------------ C1 forest
RUNS = [
    ("EXP-03b macOS · 278/242", "workload_exp03b_20261215_075426.csv", 0.599, (0.589, 0.674), "fresh"),
    ("EXP-03 macOS · 3336/2904", "workload_shift_20261215_045733.csv", 0.592, (0.473, 0.644), "fresh"),
    ("Linux native-fs", "workload_linux_exp03bn_20261215_041820.csv", 0.557, (0.543, 0.604), "fresh"),
    ("Historical v2 (pre-fix)", "workload_shift_v2_20261212_170718.csv", 0.804, (0.646, 0.952), "hist"),
    ("Virtiofs (superseded)", "workload_linux_exp03b_20261215_040805.csv", 0.571, (0.430, 0.708), "hist"),
    ("1.7B scale check", "workload_17b_full_20261215_140002.csv", 0.931, (0.895, 0.949), "scale"),
]
forest = []
for lab, fn, er, eci, sty in RUNS:
    rows = load_csv(RES / fn)
    r = med(rows, "adaptive")[0] / med(rows, "static_ssd")[0]
    lo, hi = boot_ci(rows)
    assert abs(r - er) < 0.002 and abs(lo - eci[0]) < 0.002 and abs(hi - eci[1]) < 0.002, (lab, r, lo, hi)
    forest.append((lab, r, lo, hi, sty))
    print(f"C1 {lab:30s} {r:.3f} [{lo:.3f}, {hi:.3f}]")

fig, ax = plt.subplots(figsize=(5.5, 2.35))
fig.subplots_adjust(left=0.325, right=0.985, top=0.82, bottom=0.18)
headline(fig, "Adaptive beats static SSD at 135M on both OSes")
ys = list(range(len(forest)))[::-1]
for yi, (lab, r, lo, hi, sty) in zip(ys, forest):
    c = INK if sty == "fresh" else (FAINT if sty == "hist" else ACCENT)
    ax.plot([lo, hi], [yi, yi], color=c, lw=1.3, solid_capstyle="round", zorder=3)
    if sty == "scale":
        ax.scatter([r], [yi], s=66, marker="D", facecolor=BG, edgecolor=c, linewidths=1.4, zorder=4)
    else:
        ax.scatter([r], [yi], s=54, marker="o", facecolor=c, edgecolor="none", zorder=4)
    ax.text(hi + 0.018, yi, f"{r:.3f} [{lo:.3f}, {hi:.3f}]", va="center", fontsize=FS_ANN,
            color=SUB, bbox=dict(facecolor=BG, edgecolor="none", pad=1.2), zorder=6)
ax.axvline(0.90, color=INK, ls=(0, (4, 2)), lw=1.0, zorder=1)
ax.axvline(1.0, color=FAINT, ls=(0, (1.5, 2)), lw=1.0, zorder=1)
ax.text(0.892, 5.48, r"C1 PASS $\leq$0.90$\times$ ", ha="right", va="center", fontsize=FS_ANN, color=INK)
ax.text(1.008, 5.48, " parity", ha="left", va="center", fontsize=FS_ANN, color=FAINT)
ax.set_yticks(ys); ax.set_yticklabels([f[0] for f in forest], fontsize=9.5)
for t, (_, _, _, _, sty) in zip(ax.get_yticklabels(), forest):
    if sty == "hist": t.set_color(FAINT)
ax.tick_params(axis="y", length=0)
ax.set_xlim(0.40, 1.28); ax.set_ylim(-0.55, 5.95)
ax.set_xticks([0.4, 0.6, 0.8, 1.0, 1.2])
ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
ax.set_xlabel("Adaptive / static-SSD median makespan ratio")
style_ax(ax, ygrid=True)
save(fig, "fig_c1_forest")

# --------------------------------------------------------------- EXP-03 detail
fr = load_csv(RES / "workload_exp03b_20261215_075426.csv")
hr = load_csv(RES / "workload_shift_v2_20261212_170718.csv")
fj = json.loads((RES / "workload_exp03b_20261215_075426.json").read_text())
assert fj["prompt_tokens"] == [278, 242]
POLS = ["ram_only", "static_fp16", "static_int8", "adaptive", "static_zlib", "static_ssd", "static_recompute"]
PLAB = {"ram_only": r"RAM-only$^\dagger$", "static_fp16": "FP16 (lossy)", "static_int8": "INT8 (lossy)",
        "adaptive": "Adaptive", "static_zlib": "Zlib", "static_ssd": "Static SSD",
        "static_recompute": "Recompute"}
fm_ = {p: med(fr, p) for p in POLS}; hm_ = {p: med(hr, p)[0] for p in POLS}
sw = {}
for p in POLS:
    rr = [r for r in fr if r["policy"] == p]
    sw[p] = [statistics.mean(float(r[k]) for r in rr) for k in
             ("switch_snapshot_s", "switch_place_s", "switch_restore_s")]

fig, (a1, a2) = plt.subplots(2, 1, figsize=(5.5, 3.3))
fig.subplots_adjust(left=0.165, right=0.985, top=0.83, bottom=0.10, hspace=0.68)
headline(fig, "Adaptive leads the lossless policies")
yy = list(range(len(POLS)))
for yi, p in zip(yy, POLS):
    f0, f1, f2 = fm_[p]
    c = ACCENT if p == "adaptive" else INK
    a1.plot([f1, f2], [yi, yi], color=c, lw=1.3, solid_capstyle="round", zorder=3)
    a1.scatter([hm_[p]], [yi], s=58, marker="o", facecolor=BG, edgecolor=FAINT, linewidths=1.1, zorder=4)
    a1.scatter([f0], [yi], s=58, marker="o", facecolor=c, edgecolor="none", zorder=5)
    if p in ("adaptive", "static_ssd"):
        a1.text(f0, yi - 0.52, f"{f0:.2f} s", ha="center", va="center", fontsize=FS_ANN, color=INK,
                bbox=dict(facecolor=BG, edgecolor="none", pad=1.0), zorder=7)
a1.set_yticks(yy); a1.set_yticklabels([PLAB[p] for p in POLS], fontsize=9.5)
a1.tick_params(axis="y", length=0)
a1.set_xscale("log"); a1.set_xlim(0.75, 95); a1.set_ylim(-0.62, len(POLS) - 0.38)
a1.set_xticks([1, 2, 5, 10, 20, 50]); a1.xaxis.set_major_formatter(mticker.ScalarFormatter())
a1.xaxis.set_minor_formatter(mticker.NullFormatter())
a1.set_xlabel("Makespan excl. prefill (s, log scale)")
a1.text(0.985, 0.04, r"$\bullet$ fresh EXP-03b   $\circ$ historical v2", transform=a1.transAxes,
        fontsize=FS_ANN, color=SUB, ha="right", va="bottom")
style_ax(a1, xgrid=True)
panel(a1, "A", "Makespan by policy")

SEG = [("#D8D4C9", "snapshot", INK), ("#8A867E", "place", "white"), ("#2B2A27", "restore", "white")]
for yi, p in zip(yy, POLS):
    vals = sw[p]; tot = sum(vals); left = 0.0
    for v, (c, lab, tc) in zip(vals, SEG):
        sh = v / tot * 100
        a2.barh(yi, sh, left=left, height=0.6, color=c, edgecolor="white", linewidth=0.8)
        if sh >= 14:
            a2.text(left + sh / 2, yi, lab, ha="center", va="center", fontsize=FS_ANN, color=tc)
        left += sh
    a2.text(102, yi, f"{tot:.2f} s", va="center", fontsize=FS_ANN, color=SUB)
a2.set_yticks(yy); a2.set_yticklabels([PLAB[p] for p in POLS], fontsize=9.5)
a2.tick_params(axis="y", length=0)
a2.set_xlim(0, 120); a2.set_ylim(-0.62, len(POLS) - 0.38)
a2.set_xticks([0, 25, 50, 75, 100])
a2.set_xlabel(r"Share of switch time (%; total at right)")
style_ax(a2)
panel(a2, "B", "Switch-time composition")
save(fig, "fig_exp03_detail")

# ------------------------------------------------------------------ crossover
g2 = {}
with open(RES / "exp_g2_20261212_213540.csv") as fh:
    for r in csv.DictReader(fh):
        g2.setdefault(r["method"], []).append((int(r["prefix_len"]), float(r["restore_s_median"])))
for k in g2: g2[k].sort()
Ls = [64, 128, 256, 512, 1024, 2048]
for m, s in g2.items(): assert [x[0] for x in s] == Ls, m
ratio = [r[1] / s[1] for r, s in zip(g2["recompute"], g2["ssd_warm"])]
assert abs(min(ratio) - 54.2) < 0.6 and abs(max(ratio) - 190.0) < 0.6, ratio

fig, (b1, b2) = plt.subplots(1, 2, figsize=(5.5, 2.45), gridspec_kw={"width_ratios": [1.35, 1]})
fig.subplots_adjust(left=0.115, right=0.985, top=0.77, bottom=0.16, wspace=0.30)
headline(fig, "Replay never beats SSD restore")
SER = [("ssd_warm", ACCENT, "-", "o", "SSD restore", 0.30),
       ("ssd_direct", MID, "--", "s", "SSD direct", 1.0),
       ("fp16_ram", LIGHT, "--", "v", "FP16", 0.088),
       ("int8_ram", MID, ":", "P", "INT8", 0.033),
       ("recompute", INK, ":", "x", "Replay", None)]
for m, c, ls, mk, lab, ly in SER:
    xs = [x[0] for x in g2[m]]; ys = [x[1] for x in g2[m]]
    b1.plot(xs, ys, ls, color=c, marker=mk, markersize=5.5, linewidth=1.9, zorder=3)
    b1.text(2120, ly if ly is not None else ys[-1] * 1.5, lab, fontsize=FS_ANN,
            color=INK if m in ("ssd_warm", "recompute") else SUB, va="center")
b1.set_xscale("log"); b1.set_yscale("log")
b1.set_xticks(Ls); b1.xaxis.set_major_formatter(mticker.ScalarFormatter())
b1.set_yticks([0.01, 0.1, 1, 10, 100]); b1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b1.xaxis.set_minor_formatter(mticker.NullFormatter()); b1.yaxis.set_minor_formatter(mticker.NullFormatter())
b1.set_xlim(48, 6100); b1.set_ylim(0.0012, 320)
b1.set_xlabel(r"Prefix length $L$ (tokens)")
b1.set_ylabel("Restore / replay time (s, log scale)")
style_ax(b1, ygrid=True)
panel(b1, "A", "Restore and replay")

b2.bar(range(len(Ls)), ratio, color=ACCENT, width=0.6, zorder=3)
for i, r in enumerate(ratio):
    b2.text(i, r + 6, f"{r:.0f}$\\times$", ha="center", fontsize=FS_ANN, color=INK)
b2.axhline(1.0, color=INK, ls=(0, (4, 2)), lw=1.0)
b2.text(5.42, 11, r"parity ($1\times$)", fontsize=FS_ANN, color=SUB, ha="right",
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))
b2.set_xticks(range(len(Ls))); b2.set_xticklabels([str(x) for x in Ls])
b2.set_yticks([0, 50, 100, 150, 200]); b2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
b2.set_ylim(0, 218)
b2.set_xlabel(r"Prefix length $L$ (tokens)")
b2.set_ylabel("Replay / SSD-restore ratio")
style_ax(b2)
panel(b2, "B", "Replay penalty")
save(fig, "fig_crossover")

# --------------------------------------------------------------------- Pareto
def medcol(rows, pol, col):
    return statistics.median([float(r[col]) for r in rows if r["policy"] == pol])
rows_h = {p: (medcol(hr, p, "makespan_excl_prefill_s"), medcol(hr, p, "ssd_bytes_written") / 1e6) for p in POLS}
print("Pareto (excl):", {k: (round(v[0], 2), round(v[1], 1)) for k, v in rows_h.items()})
abl = list(csv.DictReader(open(RES / "ablations_20261212_171733.csv")))
sweep = []
for tf in (0.15, 0.3, 0.6, 1.0):
    v = sorted(float(r["makespan_excl_prefill_s"]) for r in abl
               if r.get("tight_frac") and abs(float(r["tight_frac"]) - tf) < 1e-9 and r["policy"] == "adaptive")
    assert len(v) == 2, (tf, v)
    sweep.append((tf, statistics.median(v)))

fig, (c1, c2) = plt.subplots(1, 2, figsize=(5.5, 2.55))
fig.subplots_adjust(left=0.17, right=0.985, top=0.75, bottom=0.16, wspace=0.32)
headline(fig, "Adaptive cuts SSD writes and makespan")
PSTY = {
    "ram_only": (r"RAM-only$^\dagger$", FAINT, "o", True),
    "static_fp16": ("FP16 (lossy)", FAINT, "o", False),
    "static_int8": ("INT8 (lossy)", FAINT, "P", False),
    "static_zlib": ("Zlib", MID, "^", True),
    "static_ssd": ("Static SSD", INK, "s", True),
    "static_recompute": ("Recompute", MID, "x", True),
    "adaptive": ("Adaptive", ACCENT, "*", True),
}
for p, (lab, c, mk, filled) in PSTY.items():
    yv, x = rows_h[p]
    c1.scatter([x], [yv], s=240 if mk == "*" else 82, marker=mk,
               facecolor=c if filled else "white", edgecolor=INK if not filled else c,
               linewidths=1.2, zorder=5)
for p, (tx, ty) in {"static_zlib": (3.5, 6.25), "static_recompute": (3.5, 37.86),
                    "adaptive": (53.5, 3.33)}.items():
    c1.text(tx, ty, PSTY[p][0], fontsize=FS_ANN, va="center",
            color=INK if p == "adaptive" else SUB)
c1.text(90.8, 6.4, "Static SSD", fontsize=FS_ANN, va="center", ha="center", color=INK)
for p, (tx, ty) in {"static_int8": (7.0, 3.6), "ram_only": (7.0, 2.1), "static_fp16": (7.0, 1.18)}.items():
    yv, x = rows_h[p]
    c1.plot([x + 0.8, tx - 0.8], [yv, ty], color=FAINT, lw=0.9, zorder=2)
    c1.text(tx, ty, PSTY[p][0], fontsize=FS_ANN, va="center", color=SUB,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.0), zorder=6)
c1.set_yscale("log"); c1.set_ylim(1.05, 60); c1.set_xlim(-4, 106)
c1.set_yticks([1.5, 2, 3, 5, 10, 20, 40])
c1.set_yticklabels(["1.5", "2", "3", "5", "10", "20", "40"])
c1.yaxis.set_minor_formatter(mticker.NullFormatter())
c1.set_xlabel("Median SSD bytes written (MB)")
c1.set_ylabel("Median makespan\nexcl. prefill (s, log scale)", labelpad=4)
style_ax(c1, ygrid=True)
panel(c1, "A", "Makespan vs SSD writes (H v2)")

xs = [s[0] for s in sweep]; ys_ = [s[1] for s in sweep]
c2.plot(xs, ys_, "-", color=ACCENT, marker="*", markersize=10, linewidth=1.7, zorder=3)
for x, yv in sweep:
    c2.text(x, yv + 0.07, f"{yv:.2f} s", ha="center", va="bottom", fontsize=FS_ANN, color=INK,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.0), zorder=7)
c2.set_xlim(0.08, 1.08); c2.set_ylim(0.68, 1.72)
c2.set_xticks([0.15, 0.3, 0.6, 1.0]); c2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f"))
c2.set_yticks([0.8, 1.0, 1.2, 1.4, 1.6]); c2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
c2.set_xlabel("Tight-budget fraction")
c2.set_ylabel("Median makespan\nexcl. prefill (s)", labelpad=4)
style_ax(c2)
panel(c2, "B", "Adaptive budget sweep")
save(fig, "fig_pareto")

# ------------------------------------------------------------------ residuals
J = json.loads((RES / "exp_j_20261212_180745.json").read_text())
V3 = json.loads((RES / "exp_j_v3_20261213_122347.json").read_text())["metrics_v3"]
cells = J["heldout_cells"]; assert len(cells) == 19
OPS = {"ssd": (INK, "s"), "int8": (ACCENT, "P"), "fp16": (MID, "o"),
       "zlib": (MID, "^"), "recompute": (INK, "x")}
ANCH = {"ssd": (14, 12), "int8": (-24, 16), "fp16": (11, -13), "zlib": (11, 2), "recompute": (9, -3)}
fig, (d1, d2) = plt.subplots(1, 2, figsize=(5.5, 2.55))
fig.subplots_adjust(left=0.145, right=0.985, top=0.77, bottom=0.16, wspace=0.34)
headline(fig, "Cost model fails held-out prediction")
allv = [c["actual_s"] for c in cells] + [c["pred_s"] for c in cells]
mn, mx = min(allv) * 0.55, max(allv) * 1.45
for f, ls, lw, cc in [(1.0, "--", 1.1, MID), (0.8, ":", 0.9, LIGHT), (1.25, ":", 0.9, LIGHT)]:
    d1.plot([mn, mx], [mn * f, mx * f], color=cc, ls=ls, lw=lw, zorder=1)
d1.text(0.96, 0.07, "parity", transform=d1.transAxes, fontsize=FS_ANN, color=SUB, ha="right", va="bottom")
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    d1.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=56, marker=mk,
               facecolor=c, edgecolor="white", linewidths=0.6, zorder=5)
    mxm = statistics.median([x["actual_s"] for x in cs]); mym = statistics.median([x["pred_s"] for x in cs])
    dx, dy = ANCH[op]
    d1.annotate(op, (mxm, mym), textcoords="offset points", xytext=(dx, dy),
                fontsize=FS_ANN, color=c if op == "int8" else INK, va="center", zorder=6)
d1.set_xscale("log"); d1.set_yscale("log"); d1.set_xlim(mn, mx); d1.set_ylim(mn * 0.8, mx)
d1.xaxis.set_minor_formatter(mticker.NullFormatter()); d1.yaxis.set_minor_formatter(mticker.NullFormatter())
d1.set_xlabel("Actual restore time (s, log scale)")
d1.set_ylabel("Predicted restore time (s, log scale)")
style_ax(d1, ygrid=True)
panel(d1, "A", "Held-out parity (19 cells)")

order = sorted(J["metrics"], key=lambda o: -J["metrics"][o]["MAPE_pct"])
for i, op in enumerate(order):
    v1 = J["metrics"][op]["MAPE_pct"]
    c = ACCENT if op == "int8" else INK
    v3 = V3.get(op, {}).get("MAPE_pct_v3")
    if v3 is not None:
        d2.plot([v1, v3], [i, i], color=LIGHT, lw=1.2, zorder=2)
        d2.scatter([v3], [i], s=82, marker="x", color=FAINT, linewidths=1.3, zorder=4)
    d2.scatter([v1], [i], s=70, marker="o", facecolor=c, edgecolor="white", linewidths=0.7, zorder=5)
    d2.text(v1, i + 0.30, f"{v1:.1f}", ha="center", va="bottom", fontsize=FS_ANN, color=INK)
d2.axvline(20, color=INK, ls=(0, (4, 2)), lw=1.0, zorder=1)
d2.text(20.9, 1.0, "C8 limit 20%", ha="center", va="center", fontsize=FS_ANN, color=INK, rotation=90,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2), zorder=6)
d2.text(0.98, 0.97, r"$\bullet$ v1 frozen   $\times$ v3 refit", transform=d2.transAxes,
        fontsize=FS_ANN, color=SUB, ha="right", va="top")
d2.set_yticks(range(len(order))); d2.set_yticklabels(order, fontsize=9.5)
d2.tick_params(axis="y", length=0)
d2.set_xlim(0, 31); d2.set_ylim(-0.55, len(order) - 0.30)
d2.set_xticks([0, 10, 20, 30]); d2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
d2.set_xlabel(r"Held-out MAPE (%)")
style_ax(d2)
panel(d2, "B", "MAPE by operation")
save(fig, "fig_residuals")

# ------------------------------------------------------------------- pressure
dp = json.loads((RES / "live_pressure_demo_20261215_140738.json").read_text())
steps = dp["steps"]
assert [(s["pressure_level"], s["demoted"], s["token_exact"]) for s in steps] == \
       [(0.0, 0, True), (0.35, 728, True), (0.7, 1542, True)]
fig, e1 = plt.subplots(figsize=(4.4, 2.1))
fig.subplots_adjust(left=0.135, right=0.87, top=0.81, bottom=0.18)
headline(fig, "Demotions track external pressure")
xs = [0, 1, 2]
e1.bar(xs, [s["demoted"] for s in steps], color=ACCENT, width=0.52, zorder=3)
for x, s in zip(xs, steps):
    e1.text(x, s["demoted"] + 60, f"{s['demoted']:,}", ha="center", fontsize=9,
            fontweight="bold", color=INK)
e1.set_xticks(xs); e1.set_xticklabels(["0%", "35%", "70%"], fontsize=9)
e1.set_xlim(-0.55, 2.55); e1.set_ylim(0, 1900)
e1.set_yticks([0, 500, 1000, 1500])
e1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
e1.set_ylabel("Blocks demoted per request")
e1.set_xlabel(r"External RAM pressure (squeezer level)")
style_ax(e1)
e2 = e1.twinx()
bud = [s["budget_frac"] * 100 for s in steps]
e2.plot(xs, bud, "-", color=INK, marker="o", markersize=5.5, linewidth=1.5, zorder=5,
        markerfacecolor=BG, markeredgewidth=1.5)
for x, b in zip(xs, bud):
    if x < 2:
        e2.text(x + 0.08, b + 1.5, f"{b:.0f}%", fontsize=FS_ANN, color=INK, va="center")
    else:
        e2.text(x, b + 8, f"{b:.0f}%", fontsize=FS_ANN, color="white", va="center", ha="center",
                fontweight="bold")
e2.set_ylim(0, 115); e2.set_yticks([0, 50, 100])
e2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
e2.set_ylabel("Budget remaining (%)")
for side in ("top", "right"):
    e2.spines[side].set_visible(False)
e2.spines["right"].set_color(AXIS)
e2.tick_params(length=3, width=0.7, color=AXIS, labelsize=FS_ANN)
save(fig, "fig_pressure")

# ------------------------------------------------------- selectivity (App.)
LS = json.loads((RES / "exp_layer_sensitivity_20261215_113803.json").read_text())
CM = json.loads((RES / "exp_correction_maps_20261215_122244.json").read_text())
GW = json.loads((RES / "exp_groupwise_int8_20261215_151214.json").read_text())
per_layer = [LS["layers"][f"layer_{i}"]["argmax_match_span_vs_ram"] for i in range(30)]
assert sum(v >= 251 for v in per_layer) == 5 and LS["n_c7_safe_layers"] == 5
tr = CM["token_range_int8"]
assert (tr["cutoff_256"]["argmax_vs_ram"], tr["cutoff_512"]["argmax_vs_ram"],
        tr["cutoff_1024"]["argmax_vs_ram"], tr["cutoff_1536"]["argmax_vs_ram"]) == (246, 247, 247, 244)
assert CM["controls"]["fp16_all"]["argmax_vs_ram"] == 249
gw_vals = [v["argmax_vs_ram"] for v in GW["arms"].values()]
assert sorted(gw_vals) == [246, 247, 247, 248, 248]
GATE = 251

fig, (s1, s2) = plt.subplots(1, 2, figsize=(5.5, 2.4), gridspec_kw={"width_ratios": [1.25, 1]})
fig.subplots_adjust(left=0.095, right=0.985, top=0.77, bottom=0.16, wspace=0.52)
headline(fig, "No granularity makes lossy compression safe")
safe = [v >= GATE for v in per_layer]
s1.scatter([i for i in range(30) if not safe[i]], [v for v in per_layer if v < GATE],
           s=42, marker="o", facecolor=BG, edgecolor=FAINT, linewidths=1.1, zorder=4)
s1.scatter([i for i in range(30) if safe[i]], [v for v in per_layer if v >= GATE],
           s=42, marker="o", facecolor=ACCENT, edgecolor="none", zorder=5)
s1.axhline(GATE, color=INK, ls=(0, (4, 2)), lw=1.0, zorder=1)
s1.text(29.3, 253.6, "C7 gate 251/256", fontsize=FS_ANN, color=INK, ha="right", va="center",
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.2), zorder=7)
s1.text(0.02, 0.94, "5/30 layers pass alone", transform=s1.transAxes, fontsize=FS_ANN, color=SUB, va="top")
s1.set_xlim(-1, 30); s1.set_ylim(241.5, 256.5)
s1.set_xticks([0, 10, 20, 29]); s1.set_yticks([242, 246, 250, 254])
s1.set_xlabel("Layer (INT8 on one layer only)")
s1.set_ylabel("Argmax agreement with RAM (/256)")
style_ax(s1, ygrid=True)
panel(s1, "A", "Per-layer INT8")

cats = [("Whole INT8", LS["controls"]["int8_all"]["argmax_match_span_vs_ram"]),
        ("Tok. 256", tr["cutoff_256"]["argmax_vs_ram"]),
        ("Tok. 512", tr["cutoff_512"]["argmax_vs_ram"]),
        ("Tok. 1024", tr["cutoff_1024"]["argmax_vs_ram"]),
        ("Tok. 1536", tr["cutoff_1536"]["argmax_vs_ram"]),
        ("Whole FP16", CM["controls"]["fp16_all"]["argmax_vs_ram"]),
        ("Groupwise g=8", GW["arms"]["g8"]["argmax_vs_ram"])]
yy2 = list(range(len(cats)))[::-1]
for yi, (lab, v) in zip(yy2, cats):
    if lab.startswith("Groupwise"):
        s2.plot([min(gw_vals), max(gw_vals)], [yi, yi], color=INK, lw=1.3, solid_capstyle="round", zorder=3)
    s2.scatter([v], [yi], s=42, marker="o", facecolor=INK, edgecolor="none", zorder=5)
    s2.text(v + 0.35, yi, f"{v}", va="center", fontsize=FS_ANN, color=INK)
s2.axvline(GATE, color=INK, ls=(0, (4, 2)), lw=1.0, zorder=1)
s2.text(GATE, len(cats) - 0.15, " gate", fontsize=FS_ANN, color=INK, va="center")
s2.set_yticks(yy2); s2.set_yticklabels([c[0] for c in cats], fontsize=9.5)
s2.tick_params(axis="y", length=0)
s2.set_xlim(240, 256.5); s2.set_ylim(-0.55, len(cats) - 0.30)
s2.set_xticks([242, 246, 250, 254])
s2.set_xlabel("Agreement (/256)")
style_ax(s2)
panel(s2, "B", "Granularity summary")
save(fig, "fig_selectivity")

# manifest (schematic is TikZ in the .tex; not generated here)
man = {"generator": "research/figures/scripts/paper_figures_neurips.py (v3 premium-reference system)",
       "style": "reference research/figures/final/premium_style.py executed at exact print width: "
                "#FAF9F6 canvas, Arial/Helvetica stack, 13pt bold claim headline, 9.5pt panel titles, "
                "9pt labels, 8.5pt ticks+annotations, grayscale + #C85A32 accent, vector PDF; "
                "schematic Fig.1 is TikZ in main_neurips.tex",
       "sources": {}}
for fn in ["workload_exp03b_20261215_075426.csv", "workload_shift_20261215_045733.csv",
           "workload_linux_exp03bn_20261215_041820.csv", "workload_linux_exp03b_20261215_040805.csv",
           "workload_shift_v2_20261212_170718.csv", "workload_17b_full_20261215_140002.csv",
           "workload_exp03b_20261215_075426.json", "exp_g2_20261212_213540.csv",
           "ablations_20261212_171733.csv", "exp_j_20261212_180745.json",
           "exp_j_v3_20261213_122347.json", "live_pressure_demo_20261215_140738.json",
           "exp_layer_sensitivity_20261215_113803.json", "exp_correction_maps_20261215_122244.json",
           "exp_groupwise_int8_20261215_151214.json"]:
    p = RES / fn
    man["sources"][f"benchmarks/results/{fn}"] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
(OUT / "manifest.json").write_text(json.dumps(man, indent=2))
print("manifest written")
