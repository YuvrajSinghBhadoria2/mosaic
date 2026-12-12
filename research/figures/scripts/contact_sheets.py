"""Contact sheets for visual QA: thumbnails of all Wave-1 figures."""
from __future__ import annotations
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

FIGROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = FIGROOT / "contact_sheets"


def sheet(pngs, cols, out_name, title):
    rows = (len(pngs) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 3.4, rows * 2.6))
    axes = axes.flatten()
    for ax in axes:
        ax.axis("off")
    for ax, p in zip(axes, pngs):
        ax.imshow(mpimg.imread(p))
        ax.set_title(p.stem, fontsize=8)
    fig.suptitle(title, fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT / out_name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {OUT / out_name}")


def main():
    finals = sorted((FIGROOT / "final" / "png").glob("*.png"))
    arch = sorted((FIGROOT / "architecture").glob("*.png"))
    sheet(finals, 2, "contact_final_wave1.png", "MOSAIC Wave-1 final figures (thumbnails)")
    sheet(arch, 2, "contact_architecture.png", "MOSAIC architecture diagrams (thumbnails)")


if __name__ == "__main__":
    main()
