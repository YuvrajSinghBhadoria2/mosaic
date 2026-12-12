"""Figure 1 — MOSAIC architecture (reference-style redesign, SVG-native).

Warm off-white canvas, divider lines, block-grid tier containers and a
circular controller ring. Every <text> carries explicit inline font
attributes (CairoSVG-safe). Components verified against implementation:
Torchless kernel + KV accessors (vendor/torchless/kernels/q8_gemv.c),
BlockManager/Controller (src/block_manager.cpp, src/cost_model.cpp,
src/capi.cpp), driver (python/mosaic_driver.py). No results shown.
Tier names use implementation truth (zlib/FP16/INT8 codecs; DROPPED =
drop-for-recompute) — reference-style LZ4 naming is NOT used.
"""
from __future__ import annotations
import hashlib, json, pathlib, time
import sys
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg2 import Canvas, INK, TEAL, CRIMSON, NAVY, GREY, SUB

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    c = Canvas(1000, 640)
    c.header("MOSAIC runtime and KV-cache tiers",
             "Decode, snapshot, place by predicted restore cost, restore")

    # DECODE
    c.section(36, 106, "Decode")
    c.box(36, 118, 250, 64, "Torchless kernel", ["AVX2 decode"], stroke=INK)
    c.arrow([(286, 150), (314, 150)], "data")
    # KV window container with K/V block rows
    c.parts.append('<rect x="318" y="110" width="250" height="80" rx="10" fill="#FFFFFF" stroke="#D8D3C8" stroke-width="1.5"/>')
    c.text(334, 132, "KV WINDOW", size=10.5, weight=700, fill=INK, spacing=1.5)
    c.text(552, 132, "fp32", size=10, weight=400, fill=SUB, anchor="end")
    c.text(326, 154, "K", size=9, weight=700, fill=TEAL, anchor="end")
    c.text(326, 173, "V", size=9, weight=700, fill=NAVY, anchor="end")
    c.grid(334, 140, 10, 1, TEAL, 10, size=15, gap=4)
    c.grid(334, 159, 10, 1, NAVY, 10, size=15, gap=4)
    c.text(318, 208, "attention reads full prefix", size=11, weight=400, fill=SUB)

    # snapshot down to core
    c.arrow([(161, 182), (161, 230)], "data", label="snapshot", lx=173, ly=212)

    # CORE
    c.section(36, 214, "MOSAIC core")
    c.box(36, 232, 250, 68, "Block manager", ["KV blocks · accounting"], stroke=TEAL)
    c.arrow([(286, 266), (336, 266)], "control", label="budget", lx=311, ly=258, anchor="middle")
    c.box(340, 232, 240, 68, "Adaptive controller", ["cost model · budget"], stroke=INK)
    # manager -> ring input
    c.arrow([(580, 266), (656, 266), (656, 290), (683, 290)], "control")
    c.text(620, 258, "state", size=11, weight=700, fill=TEAL, anchor="middle")

    # vertical divider between flow and ring
    c.vline(596, 82, 452)

    # CONTROLLER RING (arcs first, nodes on top)
    c.section(616, 106, "Controller loop")
    cx, cy, r = 790, 290, 105
    import math
    angles = [-90, -18, 54, 126, 198]
    names = ["Observe", "Predict", "Rank", "Demote", "Execute"]
    for i in range(5):
        a1 = angles[i] + 16
        a2 = angles[(i + 1) % 5] - 16
        if i == 4:
            a2 = angles[0] - 16 + 360  # wrap: Execute(198) -> Observe(270)
            a1 = 198 + 16
        c.arc(cx, cy, r, a1, a2, "control")
    # feedback arc: Execute -> Observe is part of cycle; draw outer feedback
    c.arc(cx, cy, r + 26, 214, 252, "feedback")
    c.text(cx, cy - 4, "cost model", size=13, weight=700, fill=INK, anchor="middle")
    c.text(cx, cy + 16, "EMA · budget", size=10.5, weight=400, fill=SUB, anchor="middle")
    for a, nm in zip(angles, names):
        t = math.radians(a)
        nx, ny = cx + r * math.cos(t), cy + r * math.sin(t)
        c.circle_node(nx, ny, 27, nm)
    # ring output down to tiers (placement into Compressed container top)
    c.arrow([(728, 402), (728, 442), (400, 442), (400, 488)], "control")
    c.text(564, 434, "placement", size=11, weight=700, fill=TEAL, anchor="middle")

    # MEMORY HIERARCHY
    c.section(36, 482, "Memory hierarchy")
    tiers = [
        ("RAM (Active)", "restore: copy", TEAL, 24),
        ("Compressed (RAM)", "restore: decompress", CRIMSON, 24),
        ("NVMe SSD (Storage)", "restore: read + crc32", NAVY, 18),
        ("Dropped", "restore: replay", GREY, 0),
    ]
    for i, (t, sub, col, filled) in enumerate(tiers):
        c.tier(36 + i * 234, 492, 218, 118, t, sub, col, cols=8, rows=3, filled=filled)

    # restore path up the right margin into KV window
    c.arrow([(680, 492), (680, 470), (972, 470), (972, 150), (570, 150)], "data")
    c.text(966, 320, "restore", size=11, weight=700, fill=INK, anchor="end")  # from SSD tier (dominant measured restore path; any tier via manager)
    return c.render()


def main():
    svg = build()
    svg_path = FIGROOT / "final" / "svg" / "fig01_architecture.svg"
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(svg_path), write_to=str(FIGROOT / "final" / "pdf" / "fig01_architecture.pdf"))
    cairosvg.svg2png(url=str(svg_path), write_to=str(FIGROOT / "final" / "png" / "fig01_architecture.png"), output_width=4200)
    sources = []
    for rel in ("src/block_manager.cpp", "src/cost_model.cpp", "src/capi.cpp",
                "python/mosaic_driver.py", "vendor/torchless/kernels/q8_gemv.c",
                "research/figures/scripts/mosaicfig/svg2.py"):
        p = ROOT / rel
        sources.append({"path": rel, "sha256": sha(p), "bytes": p.stat().st_size})
    script_p = pathlib.Path(__file__).resolve()
    man = {
        "figure": "fig01_architecture",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": script_p.name, "script_sha256": sha(script_p),
        "sources": sources,
        "exports": {f: f"research/figures/final/{f}/fig01_architecture.{f}" for f in ("pdf", "svg", "png")},
        "png_dpi": 600, "viewBox": "0 0 1000 640",
        "renderer": "hand-authored SVG (mosaicfig/svg2.py) -> CairoSVG PDF/PNG; inline text attributes only (no CSS)",
        "data_availability": "DIAGRAM (source inspection; no experimental data)",
        "caption": "See research/figures/fig01_caption.md",
        "naming_note": "Reference style uses LZ4 naming; MOSAIC implementation codecs are zlib/FP16/INT8 and tier state is DROPPED (drop-for-recompute) — labels use implementation truth.",
    }
    (FIGROOT / "manifests" / "fig01_architecture_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
