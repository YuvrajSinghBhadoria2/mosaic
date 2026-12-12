"""Cover artwork v3 — LLM Inference Blog card language (greige blocks,
one clay accent, hairline curve, single payoff phrase). Decorative only."""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg3 import Canvas, INK, CLAY, CLAY_LT, G1, G2, TAUPE, FAINT, RULE2

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    c = Canvas(1400, 1000)
    c.text(90, 118, "CPU INFERENCE SYSTEMS", size=12, weight=600, fill=CLAY, spacing=2.5)
    rows = [("RAM", 8, G2, 278), ("COMPRESSED", 5, CLAY_LT, 398), ("SSD", 3, TAUPE, 518)]
    for lab, n, col, y in rows:
        c.text(90, y + 38, lab, size=12, weight=500, fill=FAINT, spacing=2)
        c.block_row(330, y, n, 92, 56, 10, col)
    # curved hairline showing shrinkage + payoff phrase (blog thumb grammar)
    c.curve((1180, 300), (1120, 540), (1330, 330), (1290, 500), "data")
    c.payoff(1110, 612, "less RAM", size=34)
    c.text(1112, 644, "same tokens", size=16, weight=400, fill=FAINT)
    c.hline(90, 730, 1310, color=RULE2)
    c.text(90, 812, "MOSAIC", size=40, weight=700, fill=INK, spacing=5)
    c.text(92, 848, "Memory-Orchestrated System for Adaptive Inference on CPUs", size=16, weight=400, fill="#5E5D59")
    return c.render()


def main():
    svg = build()
    svg_path = FIGROOT / "final" / "svg" / "fig00_cover_art.svg"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(svg_path), write_to=str(FIGROOT / "final" / "pdf" / "fig00_cover_art.pdf"))
    cairosvg.svg2png(url=str(svg_path), write_to=str(FIGROOT / "final" / "png" / "fig00_cover_art.png"), output_width=2800)
    script_p = pathlib.Path(__file__).resolve()
    man = {"figure": "fig00_cover_art", "kind": "cover",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": script_p.name, "script_sha256": sha(script_p),
           "sources": [{"path": "research/figures/scripts/mosaicfig/svg3.py",
                        "sha256": sha(ROOT / "research/figures/scripts/mosaicfig/svg3.py"),
                        "bytes": (ROOT / "research/figures/scripts/mosaicfig/svg3.py").stat().st_size}],
           "exports": {f: f"research/figures/final/{f}/fig00_cover_art.{f}" for f in ("pdf", "svg", "png")},
           "png_dpi": 400, "viewBox": "0 0 1400 1000",
           "renderer": "hand-authored SVG (mosaicfig/svg3.py, blog-reference style) -> CairoSVG",
           "data_availability": "COVER ART (decorative; no data; never evidence)",
           "alt_text": "Abstract mosaic: three rows of blocks labelled RAM (eight greige blocks), Compressed (five clay blocks) and SSD (three dark blocks), a curved hairline arrow showing the rows shrinking, and the words less RAM, same tokens. Below, the word MOSAIC in bold dark letters with the subtitle Memory-Orchestrated System for Adaptive Inference on CPUs.",
           "note": "Hero/landing artwork in the LLM Inference Blog card language (warm paper, greige blocks, single clay accent). Decorative only."}
    (FIGROOT / "manifests" / "fig00_cover_art_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
