"""Figure 1 — MOSAIC architecture (redesigned, SVG-native).

Hand-placed vector diagram (see DESIGN_DIAGNOSIS_fig01.md). Components
verified against implementation: Torchless kernel + KV accessors
(vendor/torchless/kernels/q8_gemv.c), BlockManager/Controller/CostModel
(src/block_manager.cpp, src/cost_model.cpp, src/capi.cpp), tiers
(src/block_manager.cpp), driver (python/mosaic_driver.py).
Output: editable SVG (source of truth) + CairoSVG PDF/PNG conversions.
Results are deliberately NOT shown here (Figs 2-7 carry evidence)."""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svgkit import Canvas, INK, TEAL, STEEL, SLATE, FILL

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    c = Canvas(1000, 680)
    # Title block
    c.text(28, 34, "MOSAIC runtime and KV-cache tiers", cls="title", anchor="start", size=21)
    c.text(28, 58, "Solid = KV data flow   ·   dashed teal = control decisions   ·   dashed grey = measurement feedback",
           cls="sub", anchor="start", size=12.5)

    # zones first (backgrounds must not cover later arrows)
    c.zone(24, 70, 952, 122, "DECODE")
    c.zone(24, 200, 952, 150, "MOSAIC CORE")
    c.zone(24, 462, 952, 202, "MEMORY HIERARCHY")
    # ---- DECODE zone ----
    c.box(44, 104, 300, 70, "Torchless kernel", ["AVX2 Q8_0 decode"], stroke=INK, fill=FILL)
    # KV window box with K/V strips
    c.box(400, 100, 360, 84, "KV-cache window", ["fp32 · [layers × cap × kv_dim]"], stroke=INK)
    c.parts.append('<rect x="420" y="166" width="145" height="10" rx="3" fill="#0E7C7B"/>')
    c.parts.append('<rect x="575" y="166" width="145" height="10" rx="3" fill="#1B3A5C"/>')
    c.parts.append('<text x="492" y="174.5" font-size="8.5" font-weight="bold" fill="#FFFFFF" text-anchor="middle">K</text>')
    c.parts.append('<text x="647" y="174.5" font-size="8.5" font-weight="bold" fill="#FFFFFF" text-anchor="middle">V</text>')
    c.text(400, 92, "attention reads the full prefix every step", cls="bs", anchor="start", size=11.5)

    # snapshot arrow kernel -> block manager
    c.arrow([(194, 174), (194, 240)], "data", label="snapshot KV blocks", lx=206, ly=212)

    # ---- CORE zone ----
    c.box(44, 238, 260, 88, "Block manager", ["KV blocks · accounting", "lifecycle · tiers"], stroke=TEAL)
    c.box(366, 232, 274, 100, "Adaptive controller", ["cost model (EMA) · RAM budget", "hysteresis · min residency"], stroke=INK)
    c.arrow([(304, 282), (366, 282)], "control", label="budget", lx=308, ly=274)
    c.arrow([(366, 300), (304, 300)], "feedback")
    c.text(335, 322, "state", cls="lab", anchor="middle")

    # controller -> decision diamond
    c.arrow([(503, 332), (503, 362)], "control")
    c.text(492, 350, "placement", cls="lab", anchor="end", size=11.5)
    c.diamond(503, 400, 160, 68, "cheapest", "restore?")
    # single placement arrow into the hierarchy (bands grouped by zone)
    c.arrow([(503, 434), (503, 486)], "control")

    # ---- MEMORY HIERARCHY zone ----
    c.band(44, 488, 912, 38, "RAM — resident", "restore: copy · 46,080 B/token fp32", SLATE)
    c.band(44, 534, 912, 38, "Compressed RAM", "restore: decompress on each materialization", STEEL)
    c.band(44, 580, 912, 38, "SSD — NVMe spill", "restore: read + crc32 verify", TEAL)
    c.band(44, 626, 912, 38, "Dropped / recompute", "restore: valid-prefix replay (slowest)", "#9AA3AD")

    # restore path: RAM band right edge up into KV window
    c.arrow([(956, 507), (972, 507), (972, 139), (762, 139)], "data")
    c.text(958, 320, "restore", cls="lab", anchor="end", size=11.5)
    # feedback: SSD band -> controller (measured times recalibrate EMA)
    c.arrow([(956, 599), (988, 599), (988, 282), (642, 282)], "feedback")
    c.text(815, 274, "measured times to EMA", cls="lab", anchor="middle", size=11.5)
    return c.render()


def main():
    svg = build()
    svg_path = FIGROOT / "final" / "svg" / "fig01_architecture.svg"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    import cairosvg
    pdf_path = FIGROOT / "final" / "pdf" / "fig01_architecture.pdf"
    png_path = FIGROOT / "final" / "png" / "fig01_architecture.png"
    cairosvg.svg2pdf(url=str(svg_path), write_to=str(pdf_path))
    cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), output_width=4200)
    sources = []
    for rel in ("src/block_manager.cpp", "src/cost_model.cpp", "src/capi.cpp",
                "python/mosaic_driver.py", "vendor/torchless/kernels/q8_gemv.c",
                "research/figures/scripts/mosaicfig/svgkit.py"):
        p = ROOT / rel
        sources.append({"path": rel, "sha256": sha(p), "bytes": p.stat().st_size})
    script_p = pathlib.Path(__file__).resolve()
    man = {
        "figure": "fig01_architecture",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": script_p.name, "script_sha256": sha(script_p),
        "sources": sources,
        "exports": {f: f"research/figures/final/{f}/fig01_architecture.{f}" for f in ("pdf", "svg", "png")},
        "png_dpi": 600, "viewBox": "0 0 1000 680",
        "data_availability": "DIAGRAM (source inspection; no experimental data)", "renderer": "hand-authored SVG (mosaicfig/svgkit.py) -> CairoSVG 2.9.1 PDF/PNG",
        "caption": ("MOSAIC architecture. Torchless AVX2 decode reads the full FP32 KV prefix every step. "
                    "On snapshot/switch the block manager stores sealed KV blocks (one per layer per token "
                    "range); the adaptive controller, using an EMA-calibrated cost model under a hard "
                    "accounted-RAM budget, places each block in RAM, compressed RAM, the SSD tier, or drops "
                    "it for valid-prefix recomputation (token ids always retained). Dashed teal = control "
                    "(budget/placement); dashed grey = feedback (measured operation times recalibrate the "
                    "cost model); solid = KV data flow including restore/materialization."),
    }
    (FIGROOT / "manifests" / "fig01_architecture_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
