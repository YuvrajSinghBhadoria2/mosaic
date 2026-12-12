"""Cover artwork (decorative hero image, NO data).

MOSAIC block-grid motif: a field of KV blocks (teal = resident) thinning
through crimson compression to navy spill and hollow grey evictions, with
a controller ring arc. Used for paper/blog landing only — never as evidence.
Hand-authored SVG (svg2 kit) -> CairoSVG PDF/PNG.
"""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg2 import Canvas, INK, TEAL, CRIMSON, NAVY, GREY, SUB, BG, DIV

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    c = Canvas(1600, 900)
    c.text(90, 112, "CPU INFERENCE SYSTEMS", size=13, weight=700, fill=SUB, spacing=3)
    # dense block field: teal (resident) -> crimson (compressed) -> navy (SSD) -> hollow (evicted)
    cols, rows, size, gap = 26, 7, 36, 12
    x0, y0 = 90, 160
    palette = [TEAL] * 9 + [CRIMSON] * 6 + [NAVY] * 6 + [GREY] * 5
    for r in range(rows):
        for col in range(cols):
            x = x0 + col * (size + gap)
            y = y0 + r * (size + gap)
            # eviction fade: hollow triangle grows toward bottom-right
            hollow = (col >= 21 and r >= 3) or (col >= 23 and r >= 1)
            if hollow:
                c.parts.append(
                    f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="7" fill="#EFEBE2" stroke="#D8D3C8" stroke-width="1.5"/>')
            else:
                c.parts.append(
                    f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="7" fill="{palette[col]}"/>')
    # controller ring motif: one thin full ring + node dots, top-right
    import math
    cx, cy, rr = 1380, 270, 105
    c.parts.append(f'<circle cx="{cx}" cy="{cy}" r="{rr}" fill="none" stroke="{TEAL}" stroke-width="2.5"/>')
    for a in (-90, -18, 54, 126, 198):
        t = math.radians(a)
        nx, ny = cx + rr * math.cos(t), cy + rr * math.sin(t)
        c.parts.append(f'<circle cx="{nx:.1f}" cy="{ny:.1f}" r="7" fill="{INK}"/>')
    c.hline(90, 660, 1510)
    c.text(90, 748, "MOSAIC", size=64, weight=700, fill=INK, spacing=4)
    c.text(92, 792, "Memory-Orchestrated System for Adaptive Inference on CPUs", size=19, weight=400, fill=SUB)
    return c.render()


def main():
    svg = build()
    svg_path = FIGROOT / "final" / "svg" / "fig00_cover_art.svg"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(svg_path), write_to=str(FIGROOT / "final" / "pdf" / "fig00_cover_art.pdf"))
    cairosvg.svg2png(url=str(svg_path), write_to=str(FIGROOT / "final" / "png" / "fig00_cover_art.png"), output_width=3200)
    script_p = pathlib.Path(__file__).resolve()
    man = {"figure": "fig00_cover_art", "kind": "cover",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": script_p.name, "script_sha256": sha(script_p),
           "sources": [{"path": "research/figures/scripts/mosaicfig/svg2.py",
                        "sha256": sha(ROOT / "research/figures/scripts/mosaicfig/svg2.py"),
                        "bytes": (ROOT / "research/figures/scripts/mosaicfig/svg2.py").stat().st_size}],
           "exports": {f: f"research/figures/final/{f}/fig00_cover_art.{f}" for f in ("pdf", "svg", "png")},
           "png_dpi": 400, "viewBox": "0 0 1600 900",
           "renderer": "hand-authored SVG (mosaicfig/svg2.py) -> CairoSVG",
           "data_availability": "COVER ART (decorative; no data; never evidence)",
           "alt_text": "Abstract mosaic of rounded squares: solid teal blocks on the left transitioning through crimson and navy to hollow grey blocks on the right, with partial circular arcs and the word MOSAIC in bold dark text at bottom left.",
           "note": "Hero/landing artwork in the MOSAIC block-grid motif. Decorative only."}
    (FIGROOT / "manifests" / "fig00_cover_art_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
