"""MOSAIC visual identity — single source of truth for all figures.

See research/figures/FIGURE_STYLE_GUIDE.md. Every figure script MUST
import this module instead of setting rcParams ad hoc.
"""
from __future__ import annotations
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --- Palette (colorblind-safe, restrained; encoding is never color-alone) ---
INK = "#141413"        # navy — adaptive (primary subject)
TEAL = "#6E6455"       # SSD (lossless offload)
AMBER = "#B0532F"      # INT8 (lossy)
AMBER_LT = "#C97B57"   # FP16 (lossy-near)
VERMILION = "#B0532F"  # failures / refuted claims
SLATE = "#8A867E"      # neutral / RAM-only
STEEL = "#A89C87"      # zlib (lossless compressed)
GREY_DASH = "#CFC6B4"  # recompute (always dashed)
FILL = "#F2EFE7"
GRID = "#E8E5DC"
TEXT = "#141413"
WHITE = "#ffffff"

POLICY_STYLE = {
    # color, marker, linestyle, hatch-or-linestyle notes: lossy always amber family
    "adaptive":         dict(color=INK, marker="o", linestyle="-", linewidth=2.0),
    "ram_only":         dict(color=SLATE, marker="s", linestyle="-", linewidth=1.4),
    "static_ssd":       dict(color=TEAL, marker="^", linestyle="-", linewidth=1.6),
    "static_zlib":      dict(color=STEEL, marker="D", linestyle="-", linewidth=1.4),
    "static_fp16":      dict(color=AMBER_LT, marker="v", linestyle="--", linewidth=1.4),
    "static_int8":      dict(color=AMBER, marker="P", linestyle="--", linewidth=1.6),
    "static_recompute": dict(color=GREY_DASH, marker="x", linestyle=":", linewidth=1.6),
}
POLICY_LABEL = {
    "adaptive": "MOSAIC adaptive",
    "ram_only": "RAM-only (ref.)",
    "static_ssd": "Static SSD",
    "static_zlib": "Static zlib",
    "static_fp16": "Static FP16 (lossy)",
    "static_int8": "Static INT8 (lossy)",
    "static_recompute": "Static recompute",
}

FIGSIZE_SINGLE = (3.5, 2.6)    # single-column
FIGSIZE_DOUBLE = (7.0, 3.2)    # double-column strip
FIGSIZE_DOUBLE_TALL = (7.0, 4.6)
FIGSIZE_OVERVIEW = (7.0, 4.4)
FIGSIZE_SQUARE = (3.5, 3.5)

PNG_DPI = 600


def apply_style():
    plt.rcParams.update({
        "figure.facecolor": "#FAF9F5",
        "axes.facecolor": "#FAF9F5",
        "savefig.facecolor": "#FAF9F5",
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.8,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "xtick.major.size": 3.5,
        "ytick.major.size": 3.5,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    })


def despine(ax, keep=("left", "bottom")):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(side in keep)


def panel_label(ax, label):
    ax.text(-0.07, 1.04, label, transform=ax.transAxes,
            fontsize=11, fontweight="bold", va="bottom", ha="left")


def grid_y(ax):
    ax.grid(axis="y", linestyle="--", alpha=0.7)
    ax.set_axisbelow(True)


def grid_xy(ax):
    ax.grid(axis="both", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)


# --- Paper-style helpers (v4 data figures) ---
HAIR = "#8A867E"


def paper_ax(ax, ygrid=False):
    """Quiet journal axes: hairline spines, small grey ticks, no grid by default."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#D8D4C9")
        ax.spines[side].set_linewidth(1.0)
    ax.tick_params(colors="#5E5D59", labelsize=11.5, length=4, width=0.8)
    ax.xaxis.label.set_color("#3D3C38")
    ax.yaxis.label.set_color("#3D3C38")
    ax.xaxis.label.set_fontsize(11.5)
    ax.yaxis.label.set_fontsize(11.5)
    if ygrid:
        ax.grid(axis="y", color="#E8E5DC", linestyle="-", linewidth=0.8)
        ax.set_axisbelow(True)
    return ax


def panel_head(ax, letter, text=""):
    ax.set_title(letter, loc="left", fontsize=11, fontweight="bold", color="#726F68", pad=6)
    return ax
