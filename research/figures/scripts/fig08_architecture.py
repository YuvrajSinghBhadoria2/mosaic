"""Architecture diagrams (editable vector SVG/PDF/PNG).
Drawn from source inspection (include/mosaic, src/, python/mosaic_driver.py,
benchmarks/*.py). No benchmark data plotted; manifests record this."""
from __future__ import annotations
import sys
sys.path.insert(0, "research/figures/scripts")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from mosaicfig import export
from mosaicfig.style import INK, TEAL, STEEL, SLATE, FILL, WHITE, VERMILION, apply_style

apply_style()


def new_ax(w=14, h=6):
    fig, ax = plt.subplots(figsize=(7.0, h * 0.55))
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title, sub="", ec=INK, fc=WHITE, fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                                facecolor=fc, edgecolor=ec, linewidth=1.4))
    lines = sub.split("\n") if sub else []
    if lines:
        ax.text(x + w/2, y + h * 0.68, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK)
        for i, ln in enumerate(lines):
            ax.text(x + w/2, y + h * (0.38 - 0.18 * i), ln, ha="center", va="center", fontsize=7.5, color="#444444")
    else:
        ax.text(x + w/2, y + h/2, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK)


def arrow(ax, p1, p2, label="", rad=0.0, color=None):
    color = color or INK
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="->", mutation_scale=13, color=color,
                                 linewidth=1.3, connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p1[0]+p2[0])/2 + 0.12, (p1[1]+p2[1])/2 + 0.10, label, ha="left", va="bottom", fontsize=7.5, color=color)


def title(fig, ax, text, sub=""):
    ax.text(7, 5.85, text, ha="center", fontsize=12, fontweight="bold", color=INK)
    if sub:
        ax.text(7, 5.45, sub, ha="center", fontsize=9, color=SLATE)


# ---- 1. System architecture ----
fig, ax = new_ax()
title(fig, ax, "MOSAIC system architecture", "Python orchestration · C++17 core · vendored Torchless kernel")
box(ax, 0.4, 3.9, 3.6, 1.1, "Driver", "benchmarks/*.py", ec=SLATE)
box(ax, 5.2, 3.9, 3.6, 1.1, "libmosaic", "C ABI · capi.cpp", ec=INK)
box(ax, 10.0, 3.9, 3.6, 1.1, "Torchless", "libq8 (patched)", ec=INK, fc=FILL)
box(ax, 0.4, 1.9, 3.0, 1.3, "BlockManager", "tiers · accounting", ec=TEAL)
box(ax, 3.8, 1.9, 3.0, 1.3, "CostModel", "EMA rates (s)", ec=INK)
box(ax, 7.2, 1.9, 3.0, 1.3, "Controller", "rank · hysteresis", ec=INK)
box(ax, 10.6, 1.9, 3.0, 1.3, "HwInfo", "cpuid · pressure", ec=SLATE)
box(ax, 0.4, 0.3, 3.0, 1.2, "RAM tier", "resident blocks", ec=SLATE, fs=8.5)
box(ax, 3.8, 0.3, 3.0, 1.2, "Compressed tier", "Raw·Zlib·FP16·INT8", ec=STEEL, fs=8.5)
box(ax, 7.2, 0.3, 3.0, 1.2, "SSD tier", "POSIX · crc32 · fsync", ec=TEAL, fs=8.5)
box(ax, 10.6, 0.3, 3.0, 1.2, "Recompute", "valid prefix replay", ec=SLATE, fs=8.5)
arrow(ax, (4.0, 4.45), (5.2, 4.45))
arrow(ax, (8.8, 4.45), (10.0, 4.45))
arrow(ax, (5.5, 3.9), (2.2, 3.25)); arrow(ax, (6.5, 3.9), (5.0, 3.25))
arrow(ax, (8.0, 3.9), (8.5, 3.25)); arrow(ax, (10.8, 3.9), (11.8, 3.25))
arrow(ax, (1.9, 1.9), (1.9, 1.55)); arrow(ax, (5.3, 1.9), (5.3, 1.55))
arrow(ax, (8.7, 1.9), (8.7, 1.55)); arrow(ax, (12.1, 1.9), (12.1, 1.55))
arrow(ax, (10.0, 4.0), (10.2, 3.25), rad=-0.2)
export.save_architecture(fig, "arch_system"); plt.close(fig)

# ---- 2. Block lifecycle ----
fig, ax = new_ax()
title(fig, ax, "KV block lifecycle", "sealed once (token range complete) · immutable thereafter")
states = [("RAM", "put_block", SLATE), ("COMPRESSED\nRAM", "codec blob", STEEL),
          ("SSD", "file + crc32", TEAL), ("DROPPED", "tokens retained", SLATE)]
for i, (t, s, c) in enumerate(states):
    box(ax, 0.5 + i * 3.3, 3.4, 2.7, 1.3, t, s, ec=c, fs=8.5)
arrow(ax, (3.2, 4.05), (3.55, 4.05))
arrow(ax, (6.5, 4.05), (6.85, 4.05))
arrow(ax, (9.8, 4.05), (10.15, 4.05))
box(ax, 4.6, 1.3, 4.8, 1.2, "Materialize on demand", "decompress · read · replay", ec=INK, fs=8.5)
arrow(ax, (11.5, 3.4), (9.4, 2.55), "restore", rad=0.15)
arrow(ax, (3.5, 3.4), (5.2, 2.55), "copy", rad=-0.15)
ax.text(7, 0.55, "Guards: drop requires retained token ids · SSD read verifies crc32 · corrupt/missing ⇒ replay or hard error (never silent data)",
        ha="center", fontsize=8.5, color=VERMILION)
export.save_architecture(fig, "arch_lifecycle"); plt.close(fig)

# ---- 3. Controller pipeline ----
fig, ax = new_ax()
title(fig, ax, "Adaptive controller pipeline", "single-pass ranking (v2) · min-residency hysteresis · lossless-first")
steps = [("Observe", "pressure · ticks"), ("Predict", "EMA rates\nper byte/token"),
         ("Rank", "restore-cost\nper byte freed"), ("Demote", "until ≤\nbudget"),
         ("Execute", "compress · SSD\nwrite · drop"), ("Log+learn", "decision CSV\nEMA update")]
for i, (t, s) in enumerate(steps):
    x = 0.35 + i * 2.28
    box(ax, x, 3.2, 2.05, 1.5, t, s, ec=TEAL if i < 5 else INK, fs=8.5)
    if i < 5:
        arrow(ax, (x + 2.05, 3.95), (x + 2.28, 3.95))
arrow(ax, (12.6, 3.2), (12.6, 1.9), rad=0.0)
arrow(ax, (12.6, 1.9), (1.4, 1.9), "feedback: measured times recalibrate rates", rad=0.0)
arrow(ax, (1.4, 1.9), (1.4, 3.15))
ax.text(7, 0.7, "Fallbacks: uncalibrated ⇒ SSD (lossless) · movement failure ⇒ stop, stay over budget (logged) · lossy only if allowed",
        ha="center", fontsize=8.5, color=INK)
export.save_architecture(fig, "arch_controller"); plt.close(fig)

# ---- 4. Benchmark / figure pipeline ----
fig, ax = new_ax()
title(fig, ax, "Benchmark and figure pipeline", "raw results are read-only inputs at every stage")
steps = [("Experiments", "exp_*.py"), ("Raw CSV/JSON", "results/"),
         ("Validation", "medians · sha256"), ("Statistics", "bootstrap · test"),
         ("Figures", "mosaicfig"), ("Exports+QA", "PDF/SVG/PNG")]
for i, (t, s) in enumerate(steps):
    x = 0.35 + i * 2.28
    box(ax, x, 3.2, 2.05, 1.5, t, s, ec=STEEL if i < 4 else INK, fs=8.5)
    if i < 5:
        arrow(ax, (x + 2.05, 3.95), (x + 2.28, 3.95))
box(ax, 3.9, 1.2, 6.2, 1.2, "Paper + audit", "captions cite manifests; negative results retained", ec=INK, fs=8.5)
arrow(ax, (12.2, 3.2), (10.1, 2.45), rad=0.1)
ax.text(7, 0.55, "Never: edit raw results · invent CIs · hide failed runs · substitute simulated for measured data",
        ha="center", fontsize=8.5, color=VERMILION)
export.save_architecture(fig, "arch_pipeline"); plt.close(fig)
print("saved architecture set")
