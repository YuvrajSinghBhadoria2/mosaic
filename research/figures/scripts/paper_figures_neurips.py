"""MOSAIC paper figures (OSDI/SOSP/MLSys standards) via research/figures/paper_style.py.

All figures rendered at exact final print size (1:1 with LaTeX inclusion):
full textwidth 5.5 in, pressure 4.4 in at 0.8\\textwidth. Vector PDFs +
300 DPI PNG previews in research/figures/paper/. Zero embedded titles;
takeaways live in LaTeX captions. Sub-panel labels are lowercase "(a) ..."
centered below each x-axis label. One locked POLICY_STYLE palette/marker
map across every figure (lossy INT8/FP16 always hollow).
Every value recomputed from benchmarks/results artifacts and asserted
against research/paper_rebuild/main_neurips.tex. Schematic Fig.1 is TikZ
in the .tex, not generated here.
"""
from __future__ import annotations
import csv, json, pathlib, random, statistics, hashlib, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / "benchmarks" / "results"
OUT = ROOT / "research" / "figures" / "paper"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "research/figures"))
from paper_style import POLICY_STYLE, PHASE_COLORS, apply_paper_style, style_ax, panel_label, scatter_style  # noqa: E402

apply_paper_style()
INK = "#1A1A18"; SUB = "#475569"; GRID = "#E5E7EB"
TEAL = POLICY_STYLE["adaptive"]["color"]; SLATE = POLICY_STYLE["static_ssd"]["color"]
MUTED = POLICY_STYLE["static_zlib"]["color"]; CRIMSON = POLICY_STYLE["static_recompute"]["color"]
FS_ANN = 7.5

def save(fig, stem):
    fig.savefig(OUT / f"{stem}.pdf")
    fig.savefig(OUT / f"{stem}.png", dpi=300)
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

fig, ax = plt.subplots(figsize=(5.5, 2.2))
fig.subplots_adjust(left=0.30, right=0.98, top=0.96, bottom=0.20)
ys = list(range(len(forest)))[::-1]
for yi, (lab, r, lo, hi, sty) in zip(ys, forest):
    c = TEAL if sty == "fresh" else (MUTED if sty == "hist" else SLATE)
    ax.plot([lo, hi], [yi, yi], color=c, lw=1.3, solid_capstyle="round", zorder=3)
    if sty == "scale":
        ax.scatter([r], [yi], s=70, marker="D", facecolor="white", edgecolor=c, linewidths=1.3, zorder=4)
    else:
        ax.scatter([r], [yi], s=55, marker="o", facecolor=c, edgecolor="none", zorder=4)
    ax.text(hi + 0.02, yi, f"{r:.3f} [{lo:.3f}, {hi:.3f}]", va="center", fontsize=FS_ANN,
            color=SUB, bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=6)
ax.axvline(0.90, color=INK, ls=(0, (4, 2)), lw=1.0, zorder=1)
ax.axvline(1.0, color="#94A3B8", ls=(0, (1.5, 2)), lw=1.0, zorder=1)
ax.text(0.892, 5.52, r"C1 PASS $\leq$0.90$\times$ ", ha="right", va="center", fontsize=6.8, color=INK)
ax.text(1.008, 5.52, " parity", ha="left", va="center", fontsize=6.8, color="#94A3B8")
ax.set_yticks(ys); ax.set_yticklabels([f[0] for f in forest], fontsize=7.5)
for t, (_, _, _, _, sty) in zip(ax.get_yticklabels(), forest):
    if sty == "hist": t.set_color("#94A3B8")
ax.tick_params(axis="y", length=0)
ax.set_xlim(0.40, 1.28); ax.set_ylim(-0.55, 6.0)
ax.set_xticks([0.4, 0.6, 0.8, 1.0, 1.2])
ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
ax.set_xlabel("Adaptive / static-SSD median makespan ratio")
style_ax(ax, xgrid=True)
save(fig, "fig_c1_forest")

# ------------------------------------------- EXP-03 detail (2x2 composite)
fr = load_csv(RES / "workload_exp03b_20261215_075426.csv")
hv2 = load_csv(RES / "workload_shift_v2_20261212_170718.csv")
hv1 = load_csv(RES / "workload_shift_20261212_165523.csv")
fj = json.loads((RES / "workload_exp03b_20261215_075426.json").read_text())
assert fj["prompt_tokens"] == [278, 242]
ORDER = ["ram_only", "static_int8", "static_fp16", "adaptive", "static_ssd", "static_zlib", "static_recompute"]
LABELS = {"ram_only": "RAM only", "static_int8": "INT8", "static_fp16": "FP16", "adaptive": "adaptive",
          "static_ssd": "static SSD", "static_zlib": "static Zlib", "static_recompute": "recompute"}
fm_ = {p: med(fr, p) for p in ORDER}
assert abs(fm_["adaptive"][0] - 3.572) < 0.01 and abs(fm_["static_ssd"][0] - 5.962) < 0.01

fig, axes = plt.subplots(1, 4, figsize=(5.5, 1.73))
fig.subplots_adjust(left=0.065, right=0.985, top=0.87, bottom=0.30, wspace=0.40)
fig.text(0.5, 0.975, "R: RAM   |   I8: INT8 (lossy)   |   F16: FP16 (lossy)   |   Adp: Adaptive   |   SSD: Static SSD   |   Zlib: Static Zlib   |   Rec: Recompute",
         ha="center", va="center", fontsize=6.6, color="#374151")

ax = axes[0]
style_ax(ax, ygrid=True)
for i, pol in enumerate(ORDER):
    vals = np.sort([float(r["makespan_excl_prefill_s"]) for r in fr if r["policy"] == pol])
    offs = np.linspace(-0.18, 0.18, len(vals))
    st = POLICY_STYLE[pol]
    ax.scatter(i + offs, vals, s=14 if st["marker"] == "*" else 8, marker=st["marker"], color=st["color"],
               alpha=0.55, linewidths=0.55,
               edgecolors="#64748B" if not st["filled"] else st["color"],
               facecolors="none" if not st["filled"] else st["color"], zorder=3)
    ax.plot([i - 0.22, i + 0.22], [fm_[pol][0], fm_[pol][0]], color="#111827", linewidth=1.1, zorder=5)
ax.set_yscale("log"); ax.set_ylim(0.72, 130); ax.set_xlim(-0.55, len(ORDER) - 0.45)
ax.set_yticks([1, 10, 100]); ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
ax.set_xticks(range(len(ORDER)))
ax.set_xticklabels(["R", "I8", "F16", "Adp", "SSD", "Zlib", "Rec"], rotation=0, ha="center", fontsize=5.0)
ax.set_ylabel("Makespan (s, log)")
ax.text(0.5, -0.38, "(a) Makespan by policy", transform=ax.transAxes, ha="center", va="top", fontsize=7.2)

ax = axes[1]
style_ax(ax, ygrid=True)
pols = ["adaptive", "static_ssd"]; x = np.arange(len(pols)); w = 0.34
BARCOL = {"adaptive": ("#CBD5E1", TEAL), "static_ssd": ("#CBD5E1", SLATE)}
v1med = {p: statistics.median(float(r["makespan_excl_prefill_s"]) for r in hv1 if r["policy"] == p) for p in pols}
v2med = {p: statistics.median(float(r["makespan_excl_prefill_s"]) for r in hv2 if r["policy"] == p) for p in pols}
print("Panel B medians:", {p: (round(v1med[p], 3), round(v2med[p], 3)) for p in pols})
assert abs(v2med["adaptive"] - 3.334) < 0.01 and abs(v2med["static_ssd"] - 4.149) < 0.01
assert 3.9 < v1med["adaptive"] < 4.4 and 3.5 < v1med["static_ssd"] < 4.0
for j, (ver, meds) in enumerate((("v1", v1med), ("v2", v2med))):
    for xi, p in zip(x + (j - 0.5) * w, pols):
        m = meds[p]
        ax.bar([xi], [m], width=w, color=BARCOL[p][j], zorder=3)
        ax.text(xi, m + 0.14, ver, ha="center", fontsize=7.5, color=SUB, zorder=4)
ax.set_xticks(x); ax.set_xticklabels(["adaptive", "static SSD"], rotation=0, ha="center")
ax.set_ylim(0, 5.6)
ax.set_ylabel("Median (s)")
ax.text(0.5, -0.38, "(b) Controller fix (v1 vs v2)", transform=ax.transAxes, ha="center", va="top", fontsize=7.2)

ax = axes[2]
style_ax(ax, ygrid=True)
CORDER = ORDER[:-1]  # excl. recompute (switch restore dominates; see caption)
comps = [("switch_snapshot_s", PHASE_COLORS["snapshot"], "snapshot"),
         ("switch_place_s", PHASE_COLORS["place"], "place"),
         ("switch_restore_s", PHASE_COLORS["restore"], "restore")]
bottom = np.zeros(len(CORDER)); seg = {}
for col, c, lab in comps:
    vals = np.array([statistics.median(float(r[col]) for r in fr if r["policy"] == p) for p in CORDER])
    seg[lab] = (bottom.copy(), vals)
    ax.bar(range(len(CORDER)), vals, width=0.58, bottom=bottom, color=c, edgecolor="#FFFFFF", linewidth=0.35, zorder=3)
    bottom += vals
excl = np.array([fm_[p][0] for p in CORDER])
rest = np.maximum(excl - bottom, 0)
seg["decode"] = (bottom.copy(), rest)
ax.bar(range(len(CORDER)), rest, width=0.58, bottom=bottom, color=PHASE_COLORS["decode"], edgecolor="#FFFFFF", linewidth=0.35, zorder=3)
ad_i = CORDER.index("adaptive")
print(f"Panel C adaptive phases snap/place/restore/decode: "
      f"{seg['snapshot'][1][ad_i]:.3f}/{seg['place'][1][ad_i]:.3f}/{seg['restore'][1][ad_i]:.3f}/{rest[ad_i]:.3f}")
assert abs(rest[ad_i] - 0.879) < 0.06
last = len(CORDER) - 1
_ph = [Patch(facecolor=PHASE_COLORS[k], edgecolor="#64748B", linewidth=0.5, label=k)
       for k in ("snapshot", "place", "restore", "decode")]
ax.legend(handles=_ph, loc="upper left", frameon=False, fontsize=6.2, handlelength=1.0, borderaxespad=0.2)
ax.set_xticks(range(len(CORDER)))
ax.set_xticklabels(["R", "I8", "F16", "Adp", "SSD", "Zlib"], rotation=0, ha="center", fontsize=5.0)
ax.set_xlim(-0.6, last + 0.6); ax.set_ylim(0, 6.9)
ax.set_ylabel("Seconds (median)")
ax.spines["bottom"].set_zorder(4)
ax.text(0.5, -0.38, "(c) Switch-cost breakdown", transform=ax.transAxes, ha="center", va="top", fontsize=7.2)

ax = axes[3]
style_ax(ax, ygrid=True)
tight_mb = 26910720 * 0.3 / 1e6
fvals = [statistics.median(float(r["ram_used"]) for r in hv2 if r["policy"] == p) / 1e6 for p in ORDER]
print("Panel D median ram_used MB:", [round(v, 1) for v in fvals])
assert abs(fvals[0] - 26.5) < 0.3 and abs(fvals[1] - 6.8) < 0.3 and abs(fvals[3] - 20.7) < 0.6 and fvals[4] == 0.0
for i, (p, v) in enumerate(zip(ORDER, fvals)):
    st = POLICY_STYLE[p]
    if st["filled"]:
        ax.bar([i], [v], width=0.58, color=st["color"], zorder=3)
    else:  # lossy: hatched
        ax.bar([i], [v], width=0.58, facecolor="white", edgecolor=st["color"], hatch="///", linewidth=0.8, zorder=3)
ax.axhline(tight_mb, color=CRIMSON, linestyle=(0, (4, 2)), linewidth=1.1, zorder=4)
ax.text(6.45, 28.2, "tight 8.1 MB", fontsize=6.8, color=SUB, ha="right", va="center")
ax.set_xticks(range(len(ORDER)))
ax.set_xticklabels(["R", "I8", "F16", "Adp", "SSD", "Zlib", "Rec"], rotation=0, ha="center", fontsize=5.0)
ax.set_ylim(0, 30)
ax.set_ylabel("RAM (MB)")
ax.text(0.5, -0.38, "(d) Footprint vs budget", transform=ax.transAxes, ha="center", va="top", fontsize=7.2)
fig.savefig(OUT / "fig_exp03_detail.pdf", bbox_inches="tight", pad_inches=0.04)
fig.savefig(OUT / "fig_exp03_detail.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
plt.close(fig)
print("saved fig_exp03_detail")

# ------------------------------------------------------------------ crossover
# 1x2: (a) log-log restore+replay overlay, (b) categorical ratio bars.
g2 = {}
with open(RES / "exp_g2_20261212_213540.csv") as fh:
    for r in csv.DictReader(fh):
        g2.setdefault(r["method"], []).append((int(r["prefix_len"]), float(r["restore_s_median"])))
for k in g2: g2[k].sort()
Ls = [64, 128, 256, 512, 1024, 2048]
for m, s in g2.items(): assert [x[0] for x in s] == Ls, m
ratio = [r[1] / s[1] for r, s in zip(g2["recompute"], g2["ssd_warm"])]
assert abs(min(ratio) - 54.2) < 0.6 and abs(max(ratio) - 190.0) < 0.6, ratio

fig, (b1, b2) = plt.subplots(1, 2, figsize=(5.5, 2.2), gridspec_kw={"width_ratios": [1.3, 1]})
fig.subplots_adjust(left=0.10, right=0.98, top=0.96, bottom=0.24, wspace=0.32)
SER = [("ssd_warm", SLATE, "-", "s", True, "SSD restore", 0.30),
       ("ssd_direct", MUTED, "--", "s", False, "SSD direct", 1.0),
       ("fp16_ram", MUTED, "--", "o", False, "FP16", 0.088),
       ("int8_ram", MUTED, ":", "P", False, "INT8", 0.033),
       ("recompute", CRIMSON, ":", "X", True, "Replay", None)]
for m, c, ls, mk, filled, lab, ly in SER:
    xs = [x[0] for x in g2[m]]; ys = [x[1] for x in g2[m]]
    b1.plot(xs, ys, ls, color=c, marker=mk, markersize=5,
            markerfacecolor=c if filled else "none",
            markeredgecolor=c if not filled else c, markeredgewidth=0.9, linewidth=1.7, zorder=3)
    b1.text(2150, ly if ly is not None else ys[-1] * 1.5, lab, fontsize=FS_ANN,
            color=c if m in ("ssd_warm", "recompute") else SUB, va="center")
b1.set_xscale("log"); b1.set_yscale("log")
b1.set_xticks([64, 512, 2048]); b1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b1.set_yticks([0.01, 0.1, 1, 10, 100]); b1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "%g" % v))
b1.xaxis.set_minor_formatter(mticker.NullFormatter()); b1.yaxis.set_minor_formatter(mticker.NullFormatter())
b1.set_xlim(48, 15000); b1.set_ylim(0.0012, 320)
b1.set_xlabel(r"Prefix length $L$ (tokens)")
b1.set_ylabel("Restore / replay time (s, log scale)")
style_ax(b1, ygrid=True)
panel_label(b1, "(a) Restore and replay vs $L$ (log-log)")

x = np.arange(len(Ls))
b2.bar(x, ratio, width=0.62, color=CRIMSON, zorder=3)
for i, r in enumerate(ratio):
    off_pt = 8 if i == 3 else (3 if i == 4 else 5)  # stagger 110x (+8pt) vs 106x (+3pt)
    b2.annotate(f"{r:.0f}$\\times$", xy=(i, r), xytext=(0, off_pt), textcoords="offset points",
                ha="center", va="bottom", fontsize=6.8, color=INK)
b2.axhline(1.0, color=INK, ls=(0, (4, 2)), lw=1.0)
b2.set_xticks(x); b2.set_xticklabels(["64", "128", "256", "512", "1k", "2k"], rotation=22, ha="right")
b2.set_yticks([0, 50, 100, 150, 200]); b2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
b2.set_ylim(0, max(ratio) * 1.18)
b2.set_xlabel(r"Prefix length $L$ (tokens)")
b2.set_ylabel("Replay / SSD-restore ratio")
style_ax(b2, ygrid=True)
panel_label(b2, "(b) Replay / SSD ratio by $L$")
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

fig, (c1, c2) = plt.subplots(1, 2, figsize=(5.5, 2.3))
fig.subplots_adjust(left=0.10, right=0.98, top=0.84, bottom=0.24, wspace=0.32)
PSTY_ORDER = ["adaptive", "static_ssd", "static_zlib", "ram_only", "static_recompute", "static_int8", "static_fp16"]
for p in PSTY_ORDER:
    yv, x = rows_h[p]
    st = POLICY_STYLE[p]
    ss = scatter_style(p)
    c1.scatter([x], [yv], s=240 if st["marker"] == "*" else 68, marker=st["marker"], **ss, zorder=5)
LEG_LAB = {"adaptive": "adaptive", "static_ssd": "static SSD", "static_zlib": "static Zlib",
           "ram_only": "RAM only", "static_recompute": "recompute",
           "static_int8": "INT8", "static_fp16": "FP16"}
handles = []
for p in PSTY_ORDER:
    st = POLICY_STYLE[p]
    ss = scatter_style(p)
    handles.append(Line2D([0], [0], marker=st["marker"], color="none",
                          markerfacecolor=ss["facecolor"], markeredgecolor=ss["edgecolor"],
                          markeredgewidth=ss["linewidth"], markersize=7,
                          label=LEG_LAB[p]))
fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=4,
           frameon=False, handletextpad=0.2, columnspacing=0.9, borderaxespad=0.0)
c1.set_yscale("log"); c1.set_ylim(1.05, 60); c1.set_xlim(-8, 108)
c1.set_yticks([1.5, 2, 3, 5, 10, 20, 40])
c1.set_yticklabels(["1.5", "2", "3", "5", "10", "20", "40"])
c1.yaxis.set_minor_formatter(mticker.NullFormatter())
c1.set_xlabel("Median SSD bytes written (MB)")
c1.set_ylabel("Median makespan\nexcl. prefill (s, log scale)", labelpad=4)
style_ax(c1, ygrid=True)
panel_label(c1, "(a) Makespan vs SSD writes (H v2)")

xs = [s[0] for s in sweep]; ys_ = [s[1] for s in sweep]
c2.plot(xs, ys_, "-", color=TEAL, marker="*", markersize=10, linewidth=1.7, zorder=3)
for x, yv in sweep:
    c2.text(x, yv + 0.07, f"{yv:.2f} s", ha="center", va="bottom", fontsize=FS_ANN, color=INK,
            bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=7)
c2.set_xlim(0.08, 1.08); c2.set_ylim(0.68, 1.72)
c2.set_xticks([0.15, 0.3, 0.6, 1.0]); c2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f"))
c2.set_yticks([0.8, 1.0, 1.2, 1.4, 1.6]); c2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
c2.set_xlabel("Tight-budget fraction")
c2.set_ylabel("Median makespan\nexcl. prefill (s)", labelpad=4)
style_ax(c2, ygrid=True)
panel_label(c2, "(b) Adaptive budget sweep (n=2/cell)")
save(fig, "fig_pareto")

# ------------------------------------------------------------------ residuals
J = json.loads((RES / "exp_j_20261212_180745.json").read_text())
V3 = json.loads((RES / "exp_j_v3_20261213_122347.json").read_text())["metrics_v3"]
cells = J["heldout_cells"]; assert len(cells) == 19
OPS = {"ssd": (SLATE, "s", True), "int8": (CRIMSON, "P", True), "fp16": (MUTED, "o", False),
       "zlib": (MUTED, "^", True), "recompute": (CRIMSON, "X", True)}
ANCH = {"ssd": (11, 8), "int8": (-24, 14), "fp16": (11, -13), "zlib": (11, 2), "recompute": (9, -3)}
fig, (d1, d2) = plt.subplots(1, 2, figsize=(5.5, 2.4))
fig.subplots_adjust(left=0.10, right=0.98, top=0.96, bottom=0.24, wspace=0.34)
allv = [c["actual_s"] for c in cells] + [c["pred_s"] for c in cells]
mn, mx = min(allv) * 0.55, max(allv) * 1.45
for f, ls, lw, cc in [(1.0, "--", 1.1, MUTED), (0.8, ":", 0.9, "#CBD5E1"), (1.25, ":", 0.9, "#CBD5E1")]:
    d1.plot([mn, mx], [mn * f, mx * f], color=cc, ls=ls, lw=lw, zorder=1)
d1.text(0.96, 0.07, "parity", transform=d1.transAxes, fontsize=FS_ANN, color=SUB, ha="right", va="bottom")
for op, (c, mk, filled) in OPS.items():
    cs = [x for x in cells if x["op"] == op]
    d1.scatter([x["actual_s"] for x in cs], [x["pred_s"] for x in cs], s=56, marker=mk,
               facecolor=c if filled else "none", edgecolor=c if filled else MUTED,
               linewidths=0.0 if filled else 0.9, zorder=5)
    mxm = statistics.median([x["actual_s"] for x in cs]); mym = statistics.median([x["pred_s"] for x in cs])
    dx, dy = ANCH[op]
    d1.annotate(op, (mxm, mym), textcoords="offset points", xytext=(dx, dy),
                fontsize=FS_ANN, color=c if op == "int8" else INK, va="center", zorder=6)
d1.set_xscale("log"); d1.set_yscale("log"); d1.set_xlim(mn, mx); d1.set_ylim(mn * 0.8, mx)
d1.set_xticks([1e-2, 1e-1, 1, 10])
d1.set_xticklabels([r"$10^{-2}$", r"$10^{-1}$", r"$10^{0}$", r"$10^{1}$"], fontsize=6.8)
d1.xaxis.set_minor_formatter(mticker.NullFormatter()); d1.yaxis.set_minor_formatter(mticker.NullFormatter())
d1.set_xlabel("Actual restore time (s, log scale)")
d1.set_ylabel("Predicted restore time (s, log scale)")
style_ax(d1, ygrid=True)
panel_label(d1, "(a) Held-out parity (19 cells)")

order = sorted(J["metrics"], key=lambda o: -J["metrics"][o]["MAPE_pct"])
for i, op in enumerate(order):
    v1 = J["metrics"][op]["MAPE_pct"]
    c = CRIMSON if op == "int8" else SLATE
    v3 = V3.get(op, {}).get("MAPE_pct_v3")
    if v3 is not None:
        d2.plot([v1, v3], [i, i], color="#CBD5E1", lw=1.2, zorder=2)
        d2.scatter([v3], [i], s=85, marker="x", color=MUTED, linewidths=1.3, zorder=4)
    d2.scatter([v1], [i], s=70, marker="o", facecolor=c, edgecolor="white", linewidths=0.7, zorder=5)
    d2.text(v1, i + 0.30, f"{v1:.1f}", ha="center", va="bottom", fontsize=FS_ANN, color=INK)
d2.axvline(20, color=CRIMSON, ls=(0, (4, 2)), lw=1.0, zorder=1)
d2.text(20.6, 1.0, "C8 limit 20%", ha="left", va="center", fontsize=6.8, color=CRIMSON, rotation=90,
        bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=6)
_leg = [Line2D([0], [0], marker="o", color="none", markerfacecolor=SLATE, markeredgecolor=SLATE,
               markersize=6, label="v1 frozen"),
        Line2D([0], [0], marker="x", color="none", markeredgecolor=MUTED, markeredgewidth=1.3,
               markersize=7, label="v3 refit")]
d2.legend(handles=_leg, loc="upper left", frameon=False, fontsize=6.5,
          handletextpad=0.3, borderaxespad=0.0, labelspacing=0.3)
d2.set_yticks(range(len(order))); d2.set_yticklabels(order)
d2.tick_params(axis="y", length=0)
d2.set_xlim(0, 31); d2.set_ylim(-0.55, len(order) + 0.55)
d2.set_xticks([0, 10, 20, 30]); d2.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
d2.set_xlabel("Held-out MAPE (%)")
style_ax(d2, xgrid=True)
panel_label(d2, "(b) MAPE by operation")
save(fig, "fig_residuals")

# ------------------------------------------------------------------- pressure
dp = json.loads((RES / "live_pressure_demo_20261215_140738.json").read_text())
steps = dp["steps"]
assert [(s["pressure_level"], s["demoted"], s["token_exact"]) for s in steps] == \
       [(0.0, 0, True), (0.35, 728, True), (0.7, 1542, True)]
fig, e1 = plt.subplots(figsize=(4.4, 2.0))
fig.subplots_adjust(left=0.14, right=0.86, top=0.96, bottom=0.22)
xs = [0, 1, 2]
e1.bar(xs, [s["demoted"] for s in steps], color=TEAL, width=0.52, zorder=3)
for x, s in zip(xs, steps):
    e1.text(x, s["demoted"] + 60, f"{s['demoted']:,}", ha="center", fontsize=FS_ANN,
            fontweight="bold", color=INK)
e1.set_xticks(xs); e1.set_xticklabels(["0%", "35%", "70%"])
e1.set_xlim(-0.55, 2.55); e1.set_ylim(0, 1950)
e1.set_yticks([0, 500, 1000, 1500])
e1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
e1.set_ylabel("Blocks demoted per request")
e1.set_xlabel("External RAM pressure (squeezer level)")
style_ax(e1, ygrid=True)
e2 = e1.twinx()
bud = [s["budget_frac"] * 100 for s in steps]
e2.plot(xs, bud, "-", color=SLATE, marker="o", markersize=5.5, linewidth=1.5, zorder=5,
        markerfacecolor="white", markeredgewidth=1.5)
for x, b in zip(xs, bud):
    if x < 2:
        e2.text(x + 0.08, b + 1.5, f"{b:.0f}%", fontsize=6.8, color=SLATE, va="center")
    else:
        e2.text(x, b + 8, f"{b:.0f}%", fontsize=6.8, color="white", va="center", ha="center",
                fontweight="bold")
e2.set_ylim(0, 115); e2.set_yticks([0, 50, 100])
e2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
e2.set_ylabel("Budget remaining (%)")
e2.spines["top"].set_visible(False); e2.spines["right"].set_visible(False)
e2.tick_params(length=0, labelsize=6.8)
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

fig, (s1, s2) = plt.subplots(1, 2, figsize=(5.5, 2.3), gridspec_kw={"width_ratios": [1.25, 1]})
fig.subplots_adjust(left=0.09, right=0.98, top=0.96, bottom=0.24, wspace=0.42)
safe = [v >= GATE for v in per_layer]
s1.scatter([i for i in range(30) if not safe[i]], [v for v in per_layer if v < GATE],
           s=42, marker="o", facecolor="none", edgecolor=MUTED, linewidths=0.9, zorder=4)
s1.scatter([i for i in range(30) if safe[i]], [v for v in per_layer if v >= GATE],
           s=42, marker="o", facecolor=TEAL, edgecolor="none", zorder=5)
s1.axhline(GATE, color=CRIMSON, ls=(0, (4, 2)), lw=1.0, zorder=1)
s1.text(29.3, 253.6, "C7 gate 251/256", fontsize=6.8, color=CRIMSON, ha="right", va="center",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.0), zorder=7)
s1.text(0.02, 0.94, "5/30 layers pass alone", transform=s1.transAxes, fontsize=FS_ANN, color=SUB, va="top")
s1.set_xlim(-1, 30); s1.set_ylim(241.5, 256.5)
s1.set_xticks([0, 10, 20, 29]); s1.set_yticks([242, 246, 250, 254])
s1.set_xlabel("Layer (INT8 on one layer only)")
s1.set_ylabel("Argmax agreement with RAM (/256)")
style_ax(s1, ygrid=True)
panel_label(s1, "(a) Per-layer INT8")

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
        s2.plot([min(gw_vals), max(gw_vals)], [yi, yi], color=SLATE, lw=1.3, solid_capstyle="round", zorder=3)
    s2.scatter([v], [yi], s=42, marker="o", facecolor=SLATE, edgecolor="none", zorder=5)
    s2.text(v + 0.35, yi, f"{v}", va="center", fontsize=6.8, color=INK)
s2.axvline(GATE, color=CRIMSON, ls=(0, (4, 2)), lw=1.0, zorder=1)
s2.text(GATE + 0.4, len(cats) - 0.85, "gate", fontsize=6.8, color=CRIMSON, va="center")
s2.set_yticks(yy2); s2.set_yticklabels([c[0] for c in cats])
s2.tick_params(axis="y", length=0)
s2.set_xlim(240, 256.5); s2.set_ylim(-0.55, len(cats) - 0.30)
s2.set_xticks([242, 246, 250, 254])
s2.set_xlabel("Agreement (/256)")
style_ax(s2, xgrid=True)
panel_label(s2, "(b) Granularity summary")
save(fig, "fig_selectivity")

# manifest (schematic is TikZ in the .tex; not generated here)
man = {"generator": "research/figures/scripts/paper_figures_neurips.py (v5: paper_style.py system)",
       "style": "research/figures/paper_style.py: white ground, serif/STIX, 7.5pt labels / 6.8pt ticks / 6.5pt legend at 1:1; "
                "locked POLICY_STYLE palette (adaptive teal *, SSD slate s, Zlib muted ^, RAM slate D, recompute crimson X, lossy hollow); "
                "native sizes: full-width 5.5in, pressure 4.4in; vector PDF + 300dpi PNG; schematic Fig.1 TikZ in .tex",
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
