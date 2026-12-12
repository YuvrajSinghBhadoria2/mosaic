"""Figure 1 — MOSAIC architecture (blog-reference style v4, SVG-native).

Warm paper canvas, greige block grids, single clay accent for control,
hairline arrows, tracked micro-labels. Every <text> carries explicit
inline font attributes. Components verified against implementation:
Torchless kernel + KV accessors (vendor/torchless/kernels/q8_gemv.c),
BlockManager/Controller (src/block_manager.cpp, src/cost_model.cpp,
src/capi.cpp), driver (python/mosaic_driver.py). No results shown.
Tier names use implementation truth (zlib/FP16/INT8; DROPPED = drop-for-
recompute) — never LZ4.
"""
from __future__ import annotations
import hashlib, json, math, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg3 import Canvas, INK, CLAY, G2, G3, TAUPE, FAINT, RULE, RULE2, WHITE

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build() -> str:
    c = Canvas(1000, 640)
    c.text(36, 44, "MOSAIC runtime and KV-cache tiers", size=23, weight=700, fill=INK)
    c.text(36, 68, "Decode, snapshot, place by predicted restore cost, restore", size=12.5, weight=400, fill="#64748B")
    c.hline(36, 84, 964, color=RULE2)

    # DECODE
    c.micro(36, 112, "Decode")
    c.box(36, 124, 250, 62, "Torchless kernel", ["AVX2 decode"], stroke=INK)
    c.arrow([(286, 155), (314, 155)], "data")
    c.parts.append(f'<rect x="318" y="116" width="252" height="78" rx="8" fill="{WHITE}" stroke="{RULE}" stroke-width="1.3"/>')
    c.text(334, 138, "KV WINDOW", size=10.5, weight=700, fill=INK, spacing=1.5)
    c.text(554, 138, "fp32", size=10, weight=400, fill=FAINT, anchor="end")
    c.text(328, 160, "K", size=9, weight=600, fill=TAUPE, anchor="end")
    c.text(328, 179, "V", size=9, weight=600, fill=INK, anchor="end")
    c.grid(334, 146, 10, 1, G2, 10, size=15, gap=4)
    c.grid(334, 165, 10, 1, G3, 10, size=15, gap=4)
    c.text(318, 212, "attention reads full prefix", size=11, weight=400, fill=FAINT)

    # snapshot down to core
    c.arrow([(161, 186), (161, 240)], "data", label="snapshot", lx=173, ly=220)

    # CORE
    c.micro(36, 232, "MOSAIC core")
    c.box(36, 248, 250, 64, "Block manager", ["KV blocks · accounting"], stroke=TAUPE)
    c.arrow([(286, 280), (336, 280)], "control", label="budget", lx=311, ly=272, anchor="middle")
    c.box(340, 248, 244, 64, "Adaptive controller", ["cost model · budget"], stroke=INK)
    c.arrow([(584, 280), (656, 280), (656, 298), (678, 298)], "control")
    c.text(620, 272, "state", size=11, weight=600, fill=CLAY, anchor="middle")

    # divider between flow and ring
    c.parts.append('<line x1="600" y1="84" x2="600" y2="452" stroke="#E2DFD7" stroke-width="1.2"/>')
    c.micro(620, 112, "Controller loop")

    # ring: arcs first, nodes on top
    cx, cy, r = 796, 292, 104
    angles = [-90, -18, 54, 126, 198]
    names = ["Observe", "Predict", "Rank", "Demote", "Execute"]
    for i in range(5):
        a1 = angles[i] + 16
        a2 = angles[(i + 1) % 5] - 16 + (360 if i == 4 else 0)
        if i == 4:
            a1 = 198 + 16
        c.arc(cx, cy, r, a1, a2, "control")
    c.arc(cx, cy, r + 24, 214, 254, "feedback")
    c.text(cx, cy - 4, "cost model", size=13, weight=700, fill=INK, anchor="middle")
    c.text(cx, cy + 16, "EMA · budget", size=10.5, weight=400, fill=FAINT, anchor="middle")
    for a, nm in zip(angles, names):
        t = math.radians(a)
        c.circle_node(cx + r * math.cos(t), cy + r * math.sin(t), 27, nm)

    # placement: Demote bottom -> tiers
    c.arrow([(734, 404), (734, 442), (420, 442), (420, 488)], "control")
    c.text(577, 434, "placement", size=11, weight=600, fill=CLAY, anchor="middle")

    # MEMORY HIERARCHY
    c.micro(36, 482, "Memory hierarchy")
    tiers = [
        ("RAM (Active)", "restore: copy", G2, 24),
        ("Compressed (RAM)", "restore: decompress", CLAY, 24),
        ("NVMe SSD (Storage)", "restore: read + crc32", TAUPE, 18),
        ("Dropped", "restore: replay", "#94A3B8", 0),
    ]
    for i, (t, sub, col, filled) in enumerate(tiers):
        c.tier(36 + i * 234, 492, 218, 118, t, sub, col, cols=8, rows=3, filled=filled)

    # restore: SSD top -> KV window (dominant measured restore path)
    c.arrow([(680, 492), (680, 470), (972, 470), (972, 155), (572, 155)], "data")
    c.text(966, 320, "restore", size=11, weight=600, fill=INK, anchor="end")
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
                "research/figures/scripts/mosaicfig/svg3.py"):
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
        "renderer": "hand-authored SVG (mosaicfig/svg3.py, blog-reference style) -> CairoSVG; inline text attributes only",
        "data_availability": "DIAGRAM (source inspection; no experimental data)",
        "caption": "See research/figures/fig01_caption.md",
        "naming_note": "Reference style uses LZ4 naming; MOSAIC implementation codecs are zlib/FP16/INT8 and tier state is DROPPED (drop-for-recompute) - labels use implementation truth.",
    }
    (FIGROOT / "manifests" / "fig01_architecture_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {svg_path} + pdf/png + manifest")


if __name__ == "__main__":
    main()
