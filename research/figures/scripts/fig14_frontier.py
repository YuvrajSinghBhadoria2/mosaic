"""Fig 14 FRONTIER — runtime KV reclamation (exp_reclamation).
Data identical to fig14_reclamation.py; rendering only."""
from __future__ import annotations
import glob, json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
sys.path.insert(0, "research/figures/final")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data
from premium_style import (BG, INK, SUB, ACCENT, GRAY_LIGHT, GRAY_MID, GRAY_DARK,
                           CHARCOAL, apply_frontier_style, style_axes, add_headline)


def leader(ax, xy, text, xytext, color=INK, fontsize=12, ha="left"):
    ax.plot([xy[0], xytext[0]], [xy[1], xytext[1]], color=GRAY_MID, lw=0.9, zorder=1)
    ax.text(xytext[0], xytext[1], text, ha=ha, va="center", fontsize=fontsize,
            color=color, zorder=4,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.2))


apply_frontier_style()
data.reset_provenance()
# exact source pinned from fig14 manifest (glob[-1] now hits a Linux subset file)
p = pathlib.Path("benchmarks/results/exp_reclamation_20261213_141909.json")
data._record(p.resolve())
d = json.loads(p.read_text())

fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4))
fig.subplots_adjust(left=0.075, right=0.96, top=0.81, bottom=0.09, wspace=0.30)
add_headline(fig, "Reclamation returns memory without copies")

ax = axes[0]
style_axes(ax, "A  Resident RSS by phase, first cycle", ylabel="Resident RSS (MB)")
arms = []
for arm in ("B", "C", "D"):
    r = d["arms"][arm]
    dm = r["mem_after_demote_c0"]["resident_kb"] / 1024
    rc = r.get("mem_after_reclaim_c0", {}).get("resident_kb", dm * 1024) / 1024
    rs = r["mem_after_restore_c0"]["resident_kb"] / 1024
    arms.append((arm, dm, rc, rs, r.get("reclaimed_bytes_c0", 0) / 1e6))
    print(f"arm {arm}: demote={dm:.1f} reclaim={rc:.1f} restore={rs:.1f} MB reclaimed={arms[-1][4]:.1f} MB")
for i, (arm, dm, rc, rs, rec) in enumerate(arms):
    base = i * 3
    for j, (v, c) in enumerate([(dm, GRAY_MID), (rc, GRAY_LIGHT), (rs, CHARCOAL)]):
        ax.bar([base + j], [v], width=0.8, color=c, zorder=3)
    if rec > 0:
        ax.annotate("", xy=(base + 1, rc), xytext=(base, dm),
                    arrowprops=dict(arrowstyle="->", color=CHARCOAL, lw=1.8))
        leader(ax, (base + 0.5, (dm + rc) / 2 + 15), "reclaimed",
               (base + 0.5, dm + 22), color=CHARCOAL, fontsize=11.5, ha="center")
ax.set_xticks([1, 4, 7]); ax.set_xticklabels(["B control", "C reclaim", "D adaptive"], fontsize=11.5)
ax.set_ylim(0, max(a[1] for a in arms) * 1.22)

ax = axes[1]
style_axes(ax, "B  Repeated cycles, arms C and D", ylabel="Resident RSS (MB)")
for arm, (c, mk, lab) in {"C": (GRAY_DARK, "s", "C"), "D": (ACCENT, "*", "D")}.items():
    r = d["arms"][arm]
    xs2, ys2 = [], []
    for cyc in range(3):
        xs2 += [3 * cyc, 3 * cyc + 1, 3 * cyc + 2]
        ys2 += [r[f"mem_after_demote_c{cyc}"]["resident_kb"] / 1024,
                r[f"mem_after_reclaim_c{cyc}"]["resident_kb"] / 1024,
                r[f"mem_after_restore_c{cyc}"]["resident_kb"] / 1024]
    ax.plot(xs2, ys2, "-", color=c, marker=mk, markersize=9, linewidth=2.0, zorder=3)
    leader(ax, (xs2[-1], ys2[-1]), lab, (xs2[-1] + 0.35, ys2[-1]), color=c, fontsize=13)
ax.set_xticks([1, 4, 7]); ax.set_xticklabels(["cycle 0", "cycle 1", "cycle 2"], fontsize=11.5)
ax.set_xlim(-0.4, 9.4)

fig.savefig("research/figures/final/premium/fig14_reclamation.png")
plt.close(fig)
print("saved fig14 frontier")
