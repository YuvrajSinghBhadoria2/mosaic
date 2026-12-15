import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BG = "#FAF9F6"
INK = "#191918"
HEADER = "#2B2A27"
SUB = "#5E5D59"
GRID = "#E6E4DD"
AXIS_LINE = "#D5D1C8"

ACCENT = "#C85A32"
GRAY_LIGHT = "#C5C2B8"
GRAY_MID = "#9C988E"
GRAY_DARK = "#6F6C64"
CHARCOAL = "#3F3D39"


def apply_frontier_style() -> None:
    mpl.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": BG,
        "savefig.facecolor": BG,
        "savefig.dpi": 220,
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.weight": "normal",
        "text.color": INK,
        "axes.edgecolor": AXIS_LINE,
        "axes.linewidth": 0.85,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "xtick.color": SUB,
        "ytick.color": SUB,
        "xtick.labelsize": 10.5,
        "ytick.labelsize": 10.5,
        "svg.fonttype": "none",
    })


def style_axes(ax, panel_title: str, ylabel: str = "", x_rotation: float = 0) -> None:
    ax.set_facecolor(BG)
    ax.yaxis.grid(True, color=GRID, linewidth=0.65)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, pad=6)
    ax.tick_params(axis="x", length=0, pad=7, rotation=x_rotation)
    ax.set_title(
        panel_title,
        loc="left",
        pad=12,
        fontsize=11.5,
        fontweight="normal",
        color=HEADER,
    )
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=11, color=SUB, labelpad=8)


def add_headline(fig, text: str) -> None:
    fig.text(
        0.075,
        0.935,
        text,
        # Arial first: HelveticaNeue.ttc bold face is not selected by matplotlib (renders regular)
        fontfamily=["Arial", "Helvetica Neue", "DejaVu Sans"],
        fontsize=19,
        fontweight="bold",
        color=INK,
        va="center",
    )


def draw_clean_bars(ax, x, heights, colors, width: float = 0.66, radius: float = 0.015) -> None:
    for xi, h, c in zip(x, heights, colors):
        if h <= 0:
            continue
        patch = FancyBboxPatch(
            (xi - width / 2, 0),
            width,
            h,
            boxstyle=f"round,pad=0,rounding_size={radius}",
            mutation_aspect=0.12,
            facecolor=c,
            edgecolor="none",
            zorder=3,
        )
        ax.add_patch(patch)


def draw_stacked_bars(ax, x, series_list, colors, width: float = 0.66) -> None:
    bottom = [0.0] * len(x)
    for values, color in zip(series_list, colors):
        ax.bar(
            x,
            values,
            width=width,
            bottom=bottom,
            color=color,
            edgecolor=BG,
            linewidth=1.5,
            zorder=3,
        )
        bottom = [b + v for b, v in zip(bottom, values)]
