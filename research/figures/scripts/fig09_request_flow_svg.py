"""Real request flow diagram — premium style (svg3 kit)."""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg3 import Canvas, INK, CLAY, G2, TAUPE, FAINT, RULE2, PAPER

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def save(c: Canvas, stem: str, note="diagram from source inspection; no benchmark data plotted"):
    svg = c.render()
    sp = FIGROOT / "architecture" / f"{stem}.svg"
    sp.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(sp), write_to=str(FIGROOT / "architecture" / f"{stem}.pdf"))
    cairosvg.svg2png(url=str(sp), write_to=str(FIGROOT / "architecture" / f"{stem}.png"), output_width=4200)
    script_p = pathlib.Path(__file__).resolve()
    man = {"figure": stem, "kind": "architecture",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": script_p.name, "script_sha256": sha(script_p),
           "renderer": "hand-authored SVG (mosaicfig/svg3.py, premium style) -> CairoSVG",
           "note": note, "data_availability": "DIAGRAM (source inspection; no experimental data)"}
    (FIGROOT / "manifests" / f"{stem}_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"saved {stem}")

c = Canvas(1000, 560)
c.text(36, 44, "Real request flow (actual runtime path)", size=23, weight=700, fill=INK)
c.text(36, 68, "Option-B: custom HTTP serving over patched llama.cpp with MOSAIC block placement", size=12.5, weight=400, fill="#5E5D59")
c.hline(36, 84, 964, color=RULE2)
c.micro(36, 112, "Request path")

# Main row
c.pill(36, 132, 170, 56, "Client", "POST /completion", stroke=TAUPE, tsize=12.5)
c.arrow([(206,160),(250,160)], "data")
c.box(250, 126, 190, 68, "mosaic_server.py", ["admission + routing"], stroke=INK)
c.arrow([(440,160),(484,160)], "data")
c.box(484, 126, 190, 68, "Scheduler", ["FIFO • fair-share cap"], stroke=INK)
c.arrow([(674,160),(718,160)], "data")
c.box(718, 126, 246, 68, "Patched llama.cpp", ["prefill / decode / KV access"], stroke=INK)

# Down to block manager
c.arrow([(841,194),(841,250)], "control", label="KV block ops", lx=852, ly=224)
c.box(620, 250, 344, 78, "MOSAIC Block Manager (C++)", ["measure pressure · choose tier · restore exact bytes"], stroke=CLAY)

# Tiers
c.micro(36, 270, "Placement tiers")
c.tier(36, 288, 170, 118, "RAM", "hot blocks", G2, cols=6, rows=2, filled=10)
c.tier(220, 288, 170, 118, "Compressed", "zlib lossless", CLAY, cols=6, rows=2, filled=7)
c.tier(404, 288, 170, 118, "SSD", "crc32 + fsync", TAUPE, cols=6, rows=2, filled=4)

# arrows from BM to tiers and back
c.arrow([(700,328),(574,328)], "control", label="demote cheapest", lx=637, ly=318, anchor="middle")
c.arrow([(574,372),(700,372)], "data", label="restore exact", lx=637, ly=388, anchor="middle")

# response
c.arrow([(718,160),(718,448),(206,448),(206,188)], "feedback", label="token-exact response", lx=462, ly=438, anchor="middle")
c.text(500, 520, "Lossless tiers only for correctness path · every restore validated · no silent output drift", size=11.5, weight=400, fill=FAINT, anchor="middle")

save(c, "arch_request_flow")
print("request flow rebuilt")
