"""Dark variant of Figure 1 (frontier-lab light/dark pair standard).

Reuses fig01_architecture.build() SVG verbatim, then applies a documented
deterministic color mapping for the dark canvas. Geometry/text identical;
only palette transforms. Manifest records the mapping."""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from fig01_architecture import build as build_light

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"

# order matters: longest/most-specific first
COLOR_MAP = [
    ("#FAF9F5", "#171613"),
    ("#FFFFFF", "#211F1B"),
    ("#141413", "#FAF9F5"),
    ("#726F68", "#A8A49A"),
    ("#5E5D59", "#C9C5BB"),
    ("#64748B", "#94A3B8"),
    ("#CFC6B4", "#6B6558"),
    ("#B8AE9C", "#57534A"),
    ("#6E6455", "#A89C87"),
    ("#E8E5DC", "#3A382F"),
    ("#D8D4C9", "#45413A"),
    ("#EFEBE2", "#211F1B"),
    ("#8A867E", "#A8A49A"),
    ("#94A3B8", "#57534A"),
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    svg = build_light()
    # sentinel pass prevents chained replacements (e.g. WHITE->NAVY then NAVY->sky)
    for i, (a, b) in enumerate(COLOR_MAP):
        svg = svg.replace(a, f"@@DM{i}@@")
    for i, (a, b) in enumerate(COLOR_MAP):
        svg = svg.replace(f"@@DM{i}@@", b)
    svg_path = FIGROOT / "final" / "svg" / "fig01_architecture_dark.svg"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(svg_path), write_to=str(FIGROOT / "final" / "pdf" / "fig01_architecture_dark.pdf"))
    cairosvg.svg2png(url=str(svg_path), write_to=str(FIGROOT / "final" / "png" / "fig01_architecture_dark.png"), output_width=4200)
    src_script = pathlib.Path(__file__).resolve()
    light_script = ROOT / "research/figures/scripts/fig01_architecture.py"
    man = {
        "figure": "fig01_architecture_dark",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": src_script.name, "script_sha256": sha(src_script),
        "sources": [
            {"path": "research/figures/scripts/fig01_architecture.py", "sha256": sha(light_script), "bytes": light_script.stat().st_size},
            {"path": "research/figures/scripts/mosaicfig/svg2.py", "sha256": sha(ROOT / "research/figures/scripts/mosaicfig/svg2.py"), "bytes": (ROOT / "research/figures/scripts/mosaicfig/svg2.py").stat().st_size},
        ],
        "exports": {f: f"research/figures/final/{f}/fig01_architecture_dark.{f}" for f in ("pdf", "svg", "png")},
        "png_dpi": 600, "viewBox": "0 0 1000 640",
        "renderer": "fig01_architecture.build() SVG + documented color mapping -> CairoSVG",
        "color_map": COLOR_MAP,
        "data_availability": "DIAGRAM (source inspection; no experimental data)",
        "alt_text": "Dark variant of Figure 1: same MOSAIC architecture diagram (decode band, controller ring, memory hierarchy tier containers with block grids) rendered on a dark navy canvas with light text.",
    }
    (FIGROOT / "manifests" / "fig01_architecture_dark_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
