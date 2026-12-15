"""Shared publication style for all MOSAIC paper figures (OSDI/SOSP/MLSys standards).

Import in every plotting script; configure Matplotlib once via apply_paper_style().
Figures are rendered at exact final print size (1:1, never shrunk by LaTeX):
full textwidth = 5.5 in (NeurIPS single column), pressure figure = 4.4 in.
Zero embedded figure titles — takeaways live only in LaTeX \\caption{}.
Sub-panel labels are lowercase "(a) ..." centered below each x-axis label.
"""
import matplotlib as mpl
import matplotlib.pyplot as plt

# --- Locked policy palette & marker map (never varies between figures) ---
POLICY_STYLE = {
    "adaptive":         dict(color="#0F766E", marker="*", filled=True),   # deep teal
    "static_ssd":       dict(color="#334155", marker="s", filled=True),   # dark slate
    "static_zlib":      dict(color="#64748B", marker="^", filled=True),   # muted slate
    "ram_only":         dict(color="#475569", marker="D", filled=True),   # slate diamond
    "static_recompute": dict(color="#B91C1C", marker="X", filled=True),   # muted crimson
    # Lossy reference baselines: hollow markers, muted-slate edge
    "static_int8":      dict(color="#64748B", marker="P", filled=False),
    "static_fp16":      dict(color="#64748B", marker="o", filled=False),
}
PHASE_COLORS = {"snapshot": "#CBD5E1", "place": "#64748B", "restore": "#334155", "decode": "#E2E8F0"}
LOSSY_EDGE = "#64748B"
INK = "#1A1A18"
GRID = "#E5E7EB"


def apply_paper_style():
    mpl.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Nimbus Roman", "Liberation Serif", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 7.5,
        "axes.labelsize": 7.5,
        "xtick.labelsize": 6.8,
        "ytick.labelsize": 6.8,
        "legend.fontsize": 6.5,
        "axes.linewidth": 0.65,
        "axes.edgecolor": "#334155",
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "xtick.major.width": 0.65,
        "ytick.major.width": 0.65,
        "xtick.minor.size": 0,
        "ytick.minor.size": 0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,  # enabled per-axes (horizontal only) via style_ax()
        "grid.color": GRID,
        "grid.linewidth": 0.45,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    })


def style_ax(ax, ygrid=False, xgrid=False):
    """Clean axes: top/right spines off, subtle gridlines only where requested."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(which="major", length=2.5, width=0.65, pad=3)
    ax.tick_params(which="minor", length=0)
    if ygrid:
        ax.grid(axis="y", color=GRID, lw=0.45)
    if xgrid:
        ax.grid(axis="x", color=GRID, lw=0.45)
    ax.set_axisbelow(True)
    return ax


def panel_label(ax, text, y=-0.24):
    """Lowercase sub-panel label centered below the x-axis label: '(a) Title'."""
    ax.text(0.5, y, text, transform=ax.transAxes, ha="center", va="top",
            fontsize=7.5, color=INK)
    return ax


def scatter_style(policy):
    """(facecolor, edgecolor, linewidth) for a POLICY_STYLE entry (lossy = hollow)."""
    st = POLICY_STYLE[policy]
    if st["filled"]:
        return dict(facecolor=st["color"], edgecolor=st["color"], linewidth=0.0)
    return dict(facecolor="none", edgecolor=LOSSY_EDGE, linewidth=0.9)
