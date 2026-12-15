"""NeurIPS paper figure suite v4 — premium-folder layouts at 2x canvas.

Reference: research/figures/final/premium_style.py + final/premium renders
(fig02 workload shift 2x2, fig05 recompute 3-panel, fig03/fig04/fig10/fig11).
Canvas is 2x final print width (11 in -> included at \\textwidth, scale 0.5;
pressure 8.8 in -> 0.8\\textwidth) with all sizes doubled, so effective print
sizes are: headline 14 pt Arial bold, panel titles 9.5 pt, axis labels 9 pt,
ticks/annotations 8.5-9 pt. Warm #FAF9F6 ground, ink/grays, single #C85A32
accent for the focal (adaptive / failure) series, direct name-only labels,
leader-line keys for stacked bars, no legend boxes.
Every value recomputed from benchmarks/results artifacts and asserted
against research/paper_rebuild/main_neurips.tex. Schematic Fig.1 is TikZ
in the .tex (document fonts), not generated here.
"""
from __future__ import annotations
import csv, json, pathlib, random, statistics, hashlib, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / "benchmarks" / "results"
OUT = ROOT / "research" / "figures" / "paper"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "research/figures/final"))
from premium_style import BG, INK, HEADER, SUB, GRID, AXIS_LINE, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK, CHARCOAL  # noqa: E402

PALE = "#ECE8DF"
FAINT = GRAY_MID

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 18,
    "axes.labelsize": 18, "axes.labelcolor": SUB,
    "xtick.labelsize": 17, "ytick.labelsize": 17,
    "text.color": INK,
    "axes.edgecolor": AXIS_LINE, "axes.linewidth": 1.7,
    "xtick.color": SUB, "ytick.color": SUB,
    "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.minor.size": 0, "ytick.minor.size": 0,
    "pdf.fonttype": 42,
})
FS_ANN = 17   # annotations / value labels (eff. 8.5 pt)
FS_PANEL = 19  # panel titles (eff. 9.5 pt)

def style_ax(ax, ygrid=False, xgrid=False):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS_LINE)
    ax.set_facecolor(BG)
    ax.tick_params(which="major", length=0, pad=7)
    ax.tick_params(which="minor", length=0)
    if ygrid: ax.grid(axis="y", color=GRID, lw=1.3)
    if xgrid: ax.grid(axis="x", color=GRID, lw=1.3)
    ax.set_axisbelow(True)
    return ax

def panel(ax, letter, title):
    ax.set_title(f"{letter}  {title}", loc="left", fontsize=FS_PANEL,
                 fontweight="normal", color=HEADER, pad=10)
    return ax

def headline(fig, text):
    fig.text(0.06, 0.945, text, fontfamily=["Arial", "Helvetica Neue", "DejaVu Sans"],
             fontsize=28, fontweight="bold", color=INK, va="center", ha="left")
    return fig

def leader(ax, xy, text, xytext, color=INK, fontsize=18, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=1.8, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4, bbox=dict(facecolor=BG, edgecolor="none", pad=1.5))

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

fig, ax = plt.subplots(figsize=(11.0, 4.7))
fig.subplots_adjust(left=0.30, right=0.97, top=0.82, bottom=0.17)
headline(fig, "Adaptive beats static SSD at 135M on both OSes")
ys = list(range(len(forest)))[::-1]
for yi, (lab, r, lo, hi, sty) in zip(ys, forest):
    c = INK if sty == "fresh" else (GRAY_MID if sty == "hist" else ACCENT)
    ax.plot([lo, hi], [yi, yi], color=c, lw=2.6, solid_capstyle="round", zorder=3)
    if sty == "scale":
        ax.scatter([r], [yi], s=280, marker="D", facecolor=BG, edgecolor=c, linewidths=2.6, zorder=4)
    else:
        ax.scatter([r], [yi], s=220, marker="o", facecolor=c, edgecolor="none", zorder=4)
    ax.text(hi + 0.02, yi, f"{r:.3f} [{lo:.3f}, {hi:.3f}]", va="center", fontsize=FS_ANN,
            color=SUB, bbox=dict(facecolor=BG, edgecolor="none", pad=2.0), zorder=6)
ax.axvline(0.90, color=INK, ls=(0, (5, 3)), lw=2.0, zorder=1)
ax.axvline(1.0, color=GRAY_MID, ls=(0, (2, 3)), lw=2.0, zorder=1)
ax.text(0.892, 5.55, r"C1 PASS $\leq$0.90$\times$ ", ha="right", va="center", fontsize=FS_ANN, color=INK)
ax.text(1.008, 5.55, " parity", ha="left", va="center", fontsize=FS_ANN, color=GRAY_MID)
ax.set_yticks(ys); ax.set_yticklabels([f[0] for f in forest], fontsize=18)
for t, (_, _, _, _, sty) in zip(ax.get_yticklabels(), forest):
    if sty == "hist": t.set_color(GRAY_MID)
ax.tick_params(axis="y", length=0)
ax.set_xlim(0.40, 1.28); ax.set_ylim(-0.55, 6.05)
ax.set_xticks([0.4, 0.6, 0.8, 1.0, 1.2])
ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
ax.set_xlabel("Adaptive / static-SSD median makespan ratio")
style_ax(ax, ygrid=True)
save(fig, "fig_c1_forest")

# ------------------------------------------- EXP-03 detail (2x2, fig02-style)
fr = load_csv(RES / "workload_exp03b_20261215_075426.csv")
hv2 = load_csv(RES / "workload_shift_v2_20261212_170718.csv")
hv1 = load_csv(RES / "workload_shift_20261212_165523.csv")
fj = json.loads((RES / "workload_exp03b_20261215_075426.json").read_text())
assert fj["prompt_tokens"] == [278, 242]
ORDER = ["ram_only", "static_int8", "static_fp16", "adaptive", "static_ssd", "static_zlib", "static_recompute"]
LABELS = {"ram_only": "RAM only", "static_int8": "INT8", "static_fp16": "FP16", "adaptive": "adaptive",
          "static_ssd": "static SSD", "static_zlib": "static Zlib", "static_recompute": "recompute"}
COLORS = {"ram_only": GRAY_MID, "static_int8": GRAY_DARK, "static_fp16": GRAY_LIGHT, "adaptive": ACCENT,
          "static_ssd": CHARCOAL, "static_zlib": GRAY_DARK, "static_recompute": GRAY_MID}
MARKERS = {"ram_only": "o", "static_int8": "P", "static_fp16": "v", "adaptive": "*",
           "static_ssd": "s", "static_zlib": "D", "static_recompute": "X"}
fm_ = {p: med(fr, p) for p in ORDER}
assert abs(fm_["adaptive"][0] - 3.572) < 0.01 and abs(fm_["static_ssd"][0] - 5.962) < 0.01

fig, axes = plt.subplots(2, 2, figsize=(11.0, 7.0))
fig.subplots_adjust(left=0.085, right=0.97, top=0.84, bottom=0.10, wspace=0.30, hspace=0.48)
headline(fig, "Adaptive wins under workload shift")

ax = axes[0, 0]
style_ax(ax, ygrid=True)
for i, pol in enumerate(ORDER):
    vals = np.sort([float(r["makespan_excl_prefill_s"]) for r in fr if r["policy"] == pol])
    offs = np.linspace(-0.11, 0.11, len(vals))
    ax.scatter(i + offs, vals, s=150, color=COLORS[pol], marker=MARKERS[pol], zorder=3,
               linewidths=1.2, edgecolors=CHARCOAL if pol == "static_fp16" else "none")
    ax.plot([i - 0.26, i + 0.26], [fm_[pol][0], fm_[pol][0]], color=COLORS[pol], linewidth=5.0, zorder=3)
ax.set_yscale("log"); ax.set_ylim(0.85, 130)
ax.set_yticks([1, 10, 100]); ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels(["RAM", "INT8", "FP16", "Adapt", "SSD", "Zlib", "Recomp"], fontsize=15)
ax.set_ylabel("Makespan excl. prefill (s)")
panel(ax, "A", "Makespan by policy (EXP-03b, per-rep)")

ax = axes[0, 1]
style_ax(ax, ygrid=True)
pols = ["adaptive", "static_ssd"]; x = np.arange(len(pols)); w = 0.34
BARCOL = {"adaptive": (GRAY_LIGHT, ACCENT), "static_ssd": (GRAY_LIGHT, CHARCOAL)}
v1med = {p: statistics.median(float(r["makespan_excl_prefill_s"]) for r in hv1 if r["policy"] == p) for p in pols}
v2med = {p: statistics.median(float(r["makespan_excl_prefill_s"]) for r in hv2 if r["policy"] == p) for p in pols}
print("Panel B medians:", {p: (round(v1med[p], 3), round(v2med[p], 3)) for p in pols})
assert abs(v2med["adaptive"] - 3.334) < 0.01 and abs(v2med["static_ssd"] - 4.149) < 0.01
assert 3.9 < v1med["adaptive"] < 4.4 and 3.5 < v1med["static_ssd"] < 4.0
for j, (ver, meds) in enumerate((("v1", v1med), ("v2", v2med))):
    for xi, p in zip(x + (j - 0.5) * w, pols):
        m = meds[p]
        ax.bar([xi], [m], width=w, color=BARCOL[p][j], zorder=3)
        ax.text(xi, m + 0.16, ver, ha="center", fontsize=18, color=SUB, zorder=4,
                bbox=dict(facecolor=BG, edgecolor="none", pad=1.5))
ax.set_xticks(x); ax.set_xticklabels(["adaptive", "static SSD"], fontsize=17)
ax.set_ylim(0, 5.6)
ax.set_ylabel("Median makespan\nexcl. prefill (s)")
panel(ax, "B", "Controller fix, v1 to v2")

ax = axes[1, 0]
style_ax(ax, ygrid=True)
CORDER = ORDER[:-1]  # excl. recompute (switch restore dominates; see caption)
comps = [("switch_snapshot_s", GRAY_LIGHT, "snapshot"),
         ("switch_place_s", GRAY_MID, "place"),
         ("switch_restore_s", CHARCOAL, "restore")]
bottom = np.zeros(len(CORDER)); seg = {}
for col, c, lab in comps:
    vals = np.array([statistics.median(float(r[col]) for r in fr if r["policy"] == p) for p in CORDER])
    seg[lab] = (bottom.copy(), vals)
    ax.bar(range(len(CORDER)), vals, width=0.58, bottom=bottom, color=c, edgecolor=BG, linewidth=2.4, zorder=3)
    bottom += vals
excl = np.array([fm_[p][0] for p in CORDER])
rest = np.maximum(excl - bottom, 0)
seg["decode"] = (bottom.copy(), rest)
ax.bar(range(len(CORDER)), rest, width=0.58, bottom=bottom, color=PALE, edgecolor=BG, linewidth=2.4, zorder=3)
ad_i = CORDER.index("adaptive")
print(f"Panel C adaptive phases snap/place/restore/decode: "
      f"{seg['snapshot'][1][ad_i]:.3f}/{seg['place'][1][ad_i]:.3f}/{seg['restore'][1][ad_i]:.3f}/{rest[ad_i]:.3f}")
assert abs(rest[ad_i] - 0.879) < 0.06
last = len(CORDER) - 1
for lab, (b0, vals) in seg.items():
    if vals[last] <= 0: continue
    leader(ax, (last + 0.29, b0[last] + vals[last] / 2), lab,
           (last + 0.62, b0[last] + vals[last] / 2), color=INK, fontsize=18)
ax.set_xticks(range(len(CORDER))); ax.set_xticklabels(["RAM", "INT8", "FP16", "Adapt", "SSD", "Zlib"], fontsize=15)
ax.set_xlim(-0.6, last + 2.1); ax.set_ylim(0, 6.9)
ax.set_ylabel("Seconds (median)")
panel(ax, "C", "Switch-cost breakdown")

ax = axes[1, 1]
style_ax(ax, ygrid=True)
tight_mb = 26910720 * 0.3 / 1e6
fvals = [statistics.median(float(r["ram_used"]) for r in hv2 if r["policy"] == p) / 1e6 for p in ORDER]
print("Panel D median ram_used MB:", [round(v, 1) for v in fvals])
assert abs(fvals[0] - 26.5) < 0.3 and abs(fvals[1] - 6.8) < 0.3 and abs(fvals[3] - 20.7) < 0.6 and fvals[4] == 0.0
ax.bar(range(len(ORDER)), fvals, width=0.58, color=[COLORS[p] for p in ORDER], zorder=3)
ax.axhline(tight_mb, color=GRAY_DARK, linestyle=(0, (5, 3)), linewidth=2.4, zorder=4)
ax.text(6.45, 28.2, "tight budget 8.1 MB", fontsize=FS_ANN, color=SUB, ha="right", va="center")
ax.set_xticks(range(len(ORDER))); ax.set_xticklabels(["RAM", "INT8", "FP16", "Adapt", "SSD", "Zlib", "Recomp"], fontsize=15)
ax.set_ylim(0, 30)
ax.set_ylabel("Accounted RAM (MB)")
panel(ax, "D", "Footprint vs tight budget")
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
rec_v = [x[1] for x in g2["recompute"]]

fig, (b1, b2, b3) = plt.subplots(1, 3, figsize=(11.0, 5.2), gridspec_kw={"width_ratios": [1.25, 0.9, 0.9]})
fig.subplots_adjust(left=0.13, right=0.97, top=0.82, bottom=0.16, wspace=0.34)
headline(fig, "Replay never beats SSD restore")
for m, c, ls, mk, lab, ly in [("ssd_warm", ACCENT, "-", "o", "SSD restore", 0.30),
                              ("ssd_direct", GRAY_DARK, "--", "s", "SSD direct", 1.0),
                              ("fp16_ram", GRAY_LIGHT, "--", "v", "FP16", 0.088),
                              ("int8_ram", GRAY_DARK, ":", "P", "INT8", 0.033)]:
    xs = [x[0] for x in g2[m]]; ys = [x[1] for x in g2[m]]
    b1.plot(xs, ys, ls, color=c, marker=mk, markersize=11, linewidth=3.4, zorder=3)
    b1.text(2100, ly, lab, fontsize=FS_ANN, color=INK if m == "ssd_warm" else SUB, va="center")
b1.set_xscale("log"); b1.set_yscale("log")
b1.set_xticks([64, 512, 2048]); b1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b1.set_yticks([0.01, 0.1, 1, 10]); b1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b1.xaxis.set_minor_formatter(mticker.NullFormatter()); b1.yaxis.set_minor_formatter(mticker.NullFormatter())
b1.set_xlim(48, 15000); b1.set_ylim(0.0012, 320)
b1.tick_params(axis="x", labelsize=13)
b1.set_xlabel(r"Prefix length $L$ (tokens)")
b1.set_ylabel("Restore time (s, log scale)")
style_ax(b1, ygrid=True)
panel(b1, "A", "Retrieval restore")

b2.plot(Ls, rec_v, ":", color=GRAY_DARK, marker="x", markersize=13, linewidth=3.4, zorder=3)
leader(b2, (256, rec_v[2]), "replay", (760, rec_v[2] * 0.55), color=GRAY_DARK, fontsize=FS_ANN)
b2.set_xticks([64, 512, 2048]); b2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b2.tick_params(axis="x", labelsize=15)
b2.set_xlim(0, 2200); b2.set_ylim(0, 76)
b2.set_xlabel(r"Prefix length $L$ (tokens)")
b2.set_ylabel("Replay time (s)")
style_ax(b2, ygrid=True)
panel(b2, "B", "Recompute replay")

b3.bar(range(len(Ls)), ratio, color=ACCENT, width=0.6, zorder=3)
for i, r in enumerate(ratio):
    b3.text(i, r + 7, f"{r:.0f}$\\times$", ha="center", fontsize=FS_ANN, color=INK)
b3.axhline(1.0, color=INK, ls=(0, (5, 3)), lw=2.0)
b3.set_xticks(range(len(Ls))); b3.set_xticklabels(["64", "128", "256", "512", "1k", "2k"], fontsize=15)
b3.set_yticks([0, 50, 100, 150, 200]); b3.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
b3.set_ylim(0, 222)
b3.set_xlabel(r"Prefix length $L$ (tokens)")
b3.set_ylabel("Replay / SSD-restore ratio")
style_ax(b3, ygrid=True)
panel(b3, "C", "Replay / SSD ratio")
save(fig, "fig_crossover")

# --------------------------------------------------------------------- Pareto
def medcol(rows, pol, col):
    return statistics.median([float(r[col]) for r in rows if r["policy"] == pol])
rows_h = {p: (medcol(hv2, p, "makespan_excl_prefill_s"), medcol(hv2, p, "ssd_bytes_written") / 1e6) for p in ORDER}
print("Pareto (excl):", {k: (round(v[0], 2), round(v[1], 1)) for k, v in rows_h.items()})
assert abs(rows_h["adaptive"][0] - 3.334) < 0.01 and abs(rows_h["adaptive"][1] - 48.6) < 0.5
abl = list(csv.DictReader(open(RES / "ablations_20261212_171733.csv")))
sweep = []
for tf in (0.15, 0.3, 0.6, 1.0):
    v = sorted(float(r["makespan_excl_prefill_s"]) for r in abl
               if r.get("tight_frac") and abs(float(r["tight_frac"]) - tf) < 1e-9 and r["policy"] == "adaptive")
    assert len(v) == 2, (tf, v)
    sweep.append((tf, statistics.median(v)))

fig, (c1, c2) = plt.subplots(1, 2, figsize=(11.0, 5.1))
fig.subplots_adjust(left=0.13, right=0.97, top=0.82, bottom=0.16, wspace=0.30)
headline(fig, "Adaptive cuts SSD writes and makespan")
PSTY = {
    "ram_only": (r"RAM-only$^\dagger$", GRAY_MID, "o", True),
    "static_fp16": ("FP16 (lossy)", GRAY_MID, "o", False),
    "static_int8": ("INT8 (lossy)", GRAY_MID, "P", False),
    "static_zlib": ("Zlib", GRAY_DARK, "^", True),
    "static_ssd": ("Static SSD", INK, "s", True),
    "static_recompute": ("Recompute", GRAY_DARK, "x", True),
    "adaptive": ("Adaptive", ACCENT, "*", True),
}
for p, (lab, c, mk, filled) in PSTY.items():
    yv, x = rows_h[p]
    c1.scatter([x], [yv], s=980 if mk == "*" else 380, marker=mk,
               facecolor=c if filled else BG, edgecolor=INK if not filled else c,
               linewidths=2.6, zorder=5)
for p, (tx, ty) in {"static_zlib": (3.5, 6.25), "static_recompute": (3.5, 37.86),
                    "adaptive": (53.5, 3.33)}.items():
    c1.text(tx, ty, PSTY[p][0], fontsize=FS_ANN, va="center",
            color=INK if p == "adaptive" else SUB)
c1.text(90.8, 6.4, "Static SSD", fontsize=FS_ANN, va="center", ha="center", color=INK)
for p, (tx, ty) in {"static_int8": (8.0, 4.2), "ram_only": (8.0, 2.3), "static_fp16": (8.0, 1.35)}.items():
    yv, x = rows_h[p]
    c1.plot([x + 0.8, tx - 0.8], [yv, ty], color=GRAY_MID, lw=1.8, zorder=2)
    c1.text(tx, ty, PSTY[p][0], fontsize=FS_ANN, va="center", color=SUB,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.5), zorder=6)
c1.set_yscale("log"); c1.set_ylim(1.05, 60); c1.set_xlim(-4, 106)
c1.set_yticks([1.5, 2, 3, 5, 10, 20, 40])
c1.set_yticklabels(["1.5", "2", "3", "5", "10", "20", "40"])
c1.yaxis.set_minor_formatter(mticker.NullFormatter())
c1.set_xlabel("Median SSD bytes written (MB)")
c1.set_ylabel("Median makespan\nexcl. prefill (s, log scale)", labelpad=6)
style_ax(c1, ygrid=True)
panel(c1, "A", "Makespan vs SSD writes (H v2)")

xs = [s[0] for s in sweep]; ys_ = [s[1] for s in sweep]
c2.plot(xs, ys_, "-", color=ACCENT, marker="*", markersize=21, linewidth=3.4, zorder=3)
for x, yv in sweep:
    c2.text(x, yv + 0.07, f"{yv:.2f} s", ha="center", va="bottom", fontsize=FS_ANN, color=INK,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.5), zorder=7)
c2.set_xlim(0.08, 1.08); c2.set_ylim(0.68, 1.72)
c2.set_xticks([0.15, 0.3, 0.6, 1.0]); c2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f"))
c2.set_yticks([0.8, 1.0, 1.2, 1.4, 1.6]); c2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
c2.set_xlabel("Tight-budget fraction")
c2.set_ylabel("Median makespan\nexcl. prefill (s)", labelpad=6)
style_ax(c2, ygrid=True)
panel(c2, "B", "Adaptive budget sweep (n=2/cell)")
save(fig, "fig_pareto")

# ------------------------------------------------------------------ residuals
J = json.loads((RES / "exp_j_20261212_180745.json").read_text())
V3 = json.loads((RES / "exp_j_v3_20261213_122347.json").read_text())["metrics_v3"]
cells = J["heldout_cells"]; assert len(cells) == 19
OPS = {"ssd": (CHARCOAL, "s"), "int8": (ACCENT, "P"), "fp16": (GRAY_DARK, "o"),
       "zlib": (GRAY_MID, "^"), "recompute": (GRAY_DARK, "x")}
ANCH = {"ssd": (22, 16), "int8": (-48, 28), "fp16": (22, -26), "zlib": (22, 4), "recompute": (18, -6)}
fig, (d1, d2) = plt.subplots(1, 2, figsize=(11.0, 5.1))
fig.subplots_adjust(left=0.085, right=0.97, top=0.82, bottom=0.16, wspace=0.32)
headline(fig, "Cost model fails held-out prediction")
allv = [c["actual_s"] for c in cells] + [c["pred_s"] for c in cells]
mn, mx = min(allv) * 0.55, max(allv) * 1.45
for f, ls, lw, cc in [(1.0, "--", 2.2, GRAY_MID), (0.8, ":", 1.8, GRAY_LIGHT), (1.25, ":", 1.8, GRAY_LIGHT)]:
    d1.plot([mn, mx], [mn * f, mx * f], color=cc, ls=ls, lw=lw, zorder=1)
d1.text(0.96, 0.07, "parity", transform=d1.transAxes, fontsize=FS_ANN, color=SUB, ha="right", va="bottom")
for op, (c, mk) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    d1.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=230, marker=mk,
               facecolor=c, edgecolor=BG, linewidths=1.2, zorder=5)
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
        d2.plot([v1, v3], [i, i], color=GRAY_LIGHT, lw=2.4, zorder=2)
        d2.scatter([v3], [i], s=340, marker="x", color=GRAY_MID, linewidths=2.6, zorder=4)
    d2.scatter([v1], [i], s=280, marker="o", facecolor=c, edgecolor=BG, linewidths=1.4, zorder=5)
    d2.text(v1, i + 0.30, f"{v1:.1f}", ha="center", va="bottom", fontsize=FS_ANN, color=INK)
d2.axvline(20, color=INK, ls=(0, (5, 3)), lw=2.0, zorder=1)
d2.text(20.9, 1.0, "C8 limit 20%", ha="center", va="center", fontsize=FS_ANN, color=INK, rotation=90,
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.5), zorder=6)
d2.text(0.98, 0.97, r"$\bullet$ v1 frozen   $\times$ v3 refit", transform=d2.transAxes,
        fontsize=FS_ANN, color=SUB, ha="right", va="top")
d2.set_yticks(range(len(order))); d2.set_yticklabels(order, fontsize=18)
d2.tick_params(axis="y", length=0)
d2.set_xlim(0, 31); d2.set_ylim(-0.55, len(order) - 0.30)
d2.set_xticks([0, 10, 20, 30]); d2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
d2.set_xlabel("Held-out MAPE (%)")
style_ax(d2, xgrid=True)
panel(d2, "B", "MAPE by operation")
save(fig, "fig_residuals")

# ------------------------------------------------------------------- pressure
dp = json.loads((RES / "live_pressure_demo_20261215_140738.json").read_text())
steps = dp["steps"]
assert [(s["pressure_level"], s["demoted"], s["token_exact"]) for s in steps] == \
       [(0.0, 0, True), (0.35, 728, True), (0.7, 1542, True)]
fig, e1 = plt.subplots(figsize=(8.8, 4.2))
fig.subplots_adjust(left=0.13, right=0.87, top=0.80, bottom=0.18)
headline(fig, "Demotions track external pressure")
xs = [0, 1, 2]
e1.bar(xs, [s["demoted"] for s in steps], color=ACCENT, width=0.52, zorder=3)
for x, s in zip(xs, steps):
    e1.text(x, s["demoted"] + 70, f"{s['demoted']:,}", ha="center", fontsize=19,
            fontweight="bold", color=INK)
e1.set_xticks(xs); e1.set_xticklabels(["0%", "35%", "70%"], fontsize=18)
e1.set_xlim(-0.55, 2.55); e1.set_ylim(0, 1950)
e1.set_yticks([0, 500, 1000, 1500])
e1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
e1.set_ylabel("Blocks demoted per request")
e1.set_xlabel("External RAM pressure (squeezer level)")
style_ax(e1, ygrid=True)
e2 = e1.twinx()
bud = [s["budget_frac"] * 100 for s in steps]
e2.plot(xs, bud, "-", color=INK, marker="o", markersize=11, linewidth=3.0, zorder=5,
        markerfacecolor=BG, markeredgewidth=3.0)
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
e2.spines["right"].set_color(AXIS_LINE)
e2.tick_params(length=0, labelsize=FS_ANN)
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

fig, (s1, s2) = plt.subplots(1, 2, figsize=(11.0, 4.8), gridspec_kw={"width_ratios": [1.25, 1]})
fig.subplots_adjust(left=0.10, right=0.97, top=0.82, bottom=0.16, wspace=0.42)
headline(fig, "No granularity makes lossy compression safe")
safe = [v >= GATE for v in per_layer]
s1.scatter([i for i in range(30) if not safe[i]], [v for v in per_layer if v < GATE],
           s=170, marker="o", facecolor=BG, edgecolor=GRAY_MID, linewidths=2.2, zorder=4)
s1.scatter([i for i in range(30) if safe[i]], [v for v in per_layer if v >= GATE],
           s=170, marker="o", facecolor=ACCENT, edgecolor="none", zorder=5)
s1.axhline(GATE, color=INK, ls=(0, (5, 3)), lw=2.0, zorder=1)
s1.text(29.3, 253.6, "C7 gate 251/256", fontsize=FS_ANN, color=INK, ha="right", va="center",
        bbox=dict(facecolor=BG, edgecolor="none", pad=1.5), zorder=7)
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
        s2.plot([min(gw_vals), max(gw_vals)], [yi, yi], color=INK, lw=2.6, solid_capstyle="round", zorder=3)
    s2.scatter([v], [yi], s=170, marker="o", facecolor=INK, edgecolor="none", zorder=5)
    s2.text(v + 0.35, yi, f"{v}", va="center", fontsize=FS_ANN, color=INK)
s2.axvline(GATE, color=INK, ls=(0, (5, 3)), lw=2.0, zorder=1)
s2.text(GATE + 0.4, len(cats) - 0.85, "gate", fontsize=FS_ANN, color=INK, va="center")
s2.set_yticks(yy2); s2.set_yticklabels([c[0] for c in cats], fontsize=18)
s2.tick_params(axis="y", length=0)
s2.set_xlim(240, 256.5); s2.set_ylim(-0.55, len(cats) - 0.30)
s2.set_xticks([242, 246, 250, 254])
s2.set_xlabel("Agreement (/256)")
style_ax(s2, xgrid=True)
panel(s2, "B", "Granularity summary")
save(fig, "fig_selectivity")

# manifest (schematic is TikZ in the .tex; not generated here)
man = {"generator": "research/figures/scripts/paper_figures_neurips.py (v4 premium-folder layouts, 2x canvas)",
       "style": "research/figures/final/premium_style.py constants; 11in canvas included at textwidth (scale 0.5); "
                "28pt Arial-bold headlines, 19pt panel titles, 18pt labels, 17pt ticks (all halved in print); "
                "grayscale + #C85A32 accent; vector PDF; schematic Fig.1 is TikZ in main_neurips.tex",
       "sources": {}}
for fn in ["workload_exp03b_20261215_075426.csv", "workload_shift_20261215_045733.csv",
           "workload_linux_exp03bn_20261215_041820.csv", "workload_linux_exp03b_20261215_040805.csv",
           "workload_shift_v2_20261212_170718.csv", "workload_17b_full_20261215_140002.csv",
           "workload_shift_20261212_165523.csv",
           "workload_exp03b_20261215_075426.json", "exp_g2_20261212_213540.csv",
           "ablations_20261212_171733.csv", "exp_j_20261212_180745.json",
           "exp_j_v3_20261213_122347.json", "live_pressure_demo_20261215_140738.json",
           "exp_layer_sensitivity_20261215_113803.json", "exp_correction_maps_20261215_122244.json",
           "exp_groupwise_int8_20261215_151214.json"]:
    p = RES / fn
    man["sources"][f"benchmarks/results/{fn}"] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
(OUT / "manifest.json").write_text(json.dumps(man, indent=2))
print("manifest written")
