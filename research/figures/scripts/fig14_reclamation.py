"""Fig 14 — Runtime KV reclamation: resident RSS by phase (exp_reclamation run2).
Arms B (control, no reclaim), C (demote+reclaim 65%), D (adaptive+reclaim).
Bars = resident MB at demote / after-reclaim / after-restore (cycle 0);
annotated deltas vs munmap bytes. n=1 process per arm sequence (phases are
within-arm deltas; absolute levels include allocator history — labelled)."""
from __future__ import annotations
import glob, json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
import numpy as np
from mosaicfig import data, export
from mosaicfig.style import (INK, TEAL, SLATE, VERMILION, FIGSIZE_DOUBLE_TALL,
                             apply_style, paper_ax, panel_head)

apply_style()
data.reset_provenance()
p = pathlib.Path(sorted(glob.glob("benchmarks/results/exp_reclamation_*.json"))[-1])
data._record(p.resolve())
d = json.loads(p.read_text())

fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_DOUBLE_TALL)
ax = axes[0]; paper_ax(ax, ygrid=True)
arms = []
for arm in ("B", "C", "D"):
    r = d["arms"][arm]
    dm = r["mem_after_demote_c0"]["resident_kb"] / 1024
    rc = r.get("mem_after_reclaim_c0", {}).get("resident_kb", dm * 1024) / 1024
    rs = r["mem_after_restore_c0"]["resident_kb"] / 1024
    arms.append((arm, dm, rc, rs, r.get("reclaimed_bytes_c0", 0) / 1e6))
xs = np.arange(3) * 3
for i, (arm, dm, rc, rs, rec) in enumerate(arms):
    base = i * 3
    for j, (v, c) in enumerate([(dm, SLATE), (rc, TEAL), (rs, INK)]):
        ax.bar([base + j], [v], width=0.8, color=c, zorder=3)
    if rec > 0:
        ax.annotate("", xy=(base + 1, rc), xytext=(base, dm),
                    arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.6))
        ax.text(base + 0.5, dm + 8, f"-{dm-rc:.0f} MB\n(unmap {rec:.0f})", ha="center", fontsize=10.5, color=VERMILION)
ax.set_xticks([1, 4, 7]); ax.set_xticklabels(["B control", "C reclaim", "D adaptive"], fontsize=11.5)
ax.set_ylabel("Resident RSS (MB)")
ax.set_ylim(0, max(a[1] for a in arms) * 1.22)
panel_head(ax, "A", "Phase RSS: demote / reclaim / restore (cycle 0)")

ax = axes[1]; paper_ax(ax, ygrid=True)
for arm, (c, mk, lab) in {"C": (TEAL, "s", "C"), "D": (INK, "*", "D")}.items():
    r = d["arms"][arm]
    xs2, ys2 = [], []
    for cyc in range(3):
        xs2 += [3 * cyc, 3 * cyc + 1, 3 * cyc + 2]
        ys2 += [r[f"mem_after_demote_c{cyc}"]["resident_kb"] / 1024,
                r[f"mem_after_reclaim_c{cyc}"]["resident_kb"] / 1024,
                r[f"mem_after_restore_c{cyc}"]["resident_kb"] / 1024]
    ax.plot(xs2, ys2, "-", color=c, marker=mk, markersize=8, linewidth=1.6, label=lab)
ax.set_xticks([1, 4, 7]); ax.set_xticklabels(["cycle 0", "cycle 1", "cycle 2"], fontsize=11.5)
ax.set_ylabel("Resident RSS (MB)")
ax.text(8.35, 745, "C", fontsize=13, color=TEAL, va="center", fontweight="bold")
ax.text(8.35, 686, "D", fontsize=13, color=INK, va="center", fontweight="bold")
ax.set_xlim(-0.4, 8.9)
panel_head(ax, "B", "Repeated cycles (C & D)")

man = export.save_figure(fig, "fig14_reclamation", {
    "stats_method": "single process sequence A-B-C-D; within-arm phase deltas (allocator history offsets absolutes)",
    "data_availability": "DATA AVAILABLE (exp_reclamation latest artifact)",
    "n": "1 run per arm; 3 cycles each arm C/D; prompt 4096, TPB=16"})
plt.close(fig)
print("saved fig14")
