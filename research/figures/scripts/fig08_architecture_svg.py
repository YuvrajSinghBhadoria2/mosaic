"""Architecture diagram set v3 — blog-reference style (svg3 kit).
Components verified against implementation sources (see manifests)."""
from __future__ import annotations
import hashlib, json, math, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svg3 import Canvas, INK, CLAY, CLAY_LT, G2, TAUPE, FAINT, RULE2

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIGROOT = ROOT / "research" / "figures"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(c: Canvas, stem: str, note="diagram from source inspection; no benchmark data plotted"):
    svg = c.render()
    sp = FIGROOT / "architecture" / f"{stem}.svg"
    sp.write_text(svg)
    import cairosvg
    cairosvg.svg2pdf(url=str(sp), write_to=str(FIGROOT / "architecture" / f"{stem}.pdf"))
    cairosvg.svg2png(url=str(sp), write_to=str(FIGROOT / "architecture" / f"{stem}.png"), output_width=4200)
    sources = []
    for rel in ("src/block_manager.cpp", "src/cost_model.cpp", "src/capi.cpp",
                "python/mosaic_driver.py", "vendor/torchless/kernels/q8_gemv.c",
                "research/figures/scripts/mosaicfig/svg3.py"):
        p = ROOT / rel
        sources.append({"path": rel, "sha256": sha(p), "bytes": p.stat().st_size})
    script_p = pathlib.Path(__file__).resolve()
    man = {"figure": stem, "kind": "architecture",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": script_p.name, "script_sha256": sha(script_p),
           "sources": sources, "png_dpi": 600,
           "renderer": "hand-authored SVG (mosaicfig/svg3.py, blog-reference style) -> CairoSVG; inline text attributes only",
           "note": note, "data_availability": "DIAGRAM (source inspection; no experimental data)"}
    (FIGROOT / "manifests" / f"{stem}_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"saved {stem}")


def header(c, t, s):
    c.text(36, 44, t, size=23, weight=700, fill=INK)
    c.text(36, 68, s, size=12.5, weight=400, fill="#64748B")
    c.hline(36, 84, 964, color=RULE2)


# ---- system ----
c = Canvas(1000, 540)
header(c, "MOSAIC system components", "Solid = KV data flow · dashed clay = control · dotted grey = feedback")
c.micro(36, 112, "Harness + kernel")
c.box(36, 124, 250, 62, "Driver", ["benchmarks"], stroke=INK)
c.box(330, 124, 290, 62, "Torchless kernel", ["AVX2 decode · KV window"], stroke=INK)
c.box(664, 124, 280, 62, "libmosaic", ["C ABI · capi.cpp"], stroke=INK)
c.arrow([(286, 155), (330, 155)], "data")
c.arrow([(620, 155), (664, 155)], "control")
c.arrow([(475, 186), (475, 214), (200, 214), (200, 240)], "data", label="KV blocks", lx=337, ly=206, anchor="middle")
c.micro(36, 232, "MOSAIC core")
c.box(36, 246, 280, 72, "Block manager", ["accounting · lifecycle"], stroke=TAUPE)
c.box(370, 246, 300, 72, "Controller", ["cost model · budget"], stroke=INK)
c.box(724, 246, 240, 72, "HwInfo", ["cpuid · pressure"], stroke=INK)
c.arrow([(316, 282), (370, 282)], "control", label="budget", lx=343, ly=274, anchor="middle")
c.arrow([(670, 282), (724, 282)], "feedback")
c.arrow([(520, 318), (520, 352)], "control")
c.micro(36, 352, "Tiers")
for i, (t, sub, col, filled) in enumerate([
        ("RAM (Active)", "restore: copy", G2, 24),
        ("Compressed (RAM)", "restore: decompress", CLAY, 24),
        ("NVMe SSD (Storage)", "restore: read + crc32", TAUPE, 18),
        ("Dropped", "restore: replay", "#94A3B8", 0)]):
    c.tier(36 + i * 234, 362, 218, 130, t, sub, col, cols=8, rows=3, filled=filled)
save(c, "arch_system")

# ---- lifecycle ----
c = Canvas(1000, 520)
header(c, "KV block lifecycle", "Sealed once · immutable thereafter")
c.micro(36, 118, "Placement states")
pills = [("Hot RAM", "put_block", TAUPE), ("Compressed RAM", "codec blob", CLAY),
         ("NVMe SSD", "file + crc32", INK), ("Dropped", "tokens retained", "#94A3B8")]
for i, (t, s_, col) in enumerate(pills):
    c.pill(36 + i * 250, 140, 180, 58, t, s_, stroke=col, tsize=12.5)
    if i < 3:
        lab = ["compress", "offload", "drop"][i]
        c.arrow([(216 + i * 250, 169), (282 + i * 250, 169)], "control", label=lab, lx=249 + i * 250, ly=161, anchor="middle")
c.pill(330, 330, 340, 58, "Materialize", "decompress · read · replay", stroke=INK, tsize=13)
c.arrow([(126, 198), (126, 300), (330, 359)], "data", label="copy", lx=138, ly=280)
c.arrow([(876, 198), (876, 300), (672, 359)], "data", label="restore", lx=864, ly=280, anchor="end")
save(c, "arch_lifecycle", note="Guards: drop requires retained token ids; SSD read verifies crc32; corrupt/missing: replay or hard error (never silent data). Diagram from source inspection.")

# ---- controller ring ----
c = Canvas(1000, 540)
header(c, "Adaptive controller pipeline", "Single-pass ranking · hysteresis · lossless-first")
cx, cy, r = 320, 300, 128
angles = [-90, -18, 54, 126, 198]
names = ["Observe", "Predict", "Rank", "Demote", "Execute"]
for i in range(5):
    a1 = angles[i] + 15
    a2 = angles[(i + 1) % 5] - 15 + (360 if i == 4 else 0)
    if i == 4:
        a1 = 198 + 15
    c.arc(cx, cy, r, a1, a2, "control")
c.arc(cx, cy, r + 30, 214, 254, "feedback")
c.text(cx, cy - 4, "cost model", size=13, weight=700, fill=INK, anchor="middle")
c.text(cx, cy + 16, "EMA · budget", size=10.5, weight=400, fill=FAINT, anchor="middle")
for a, nm in zip(angles, names):
    t = math.radians(a)
    c.circle_node(cx + r * math.cos(t), cy + r * math.sin(t), 34, nm, tsize=12)
c.text(560, 230, "Fallbacks", size=12, weight=700, fill=INK)
c.hline(560, 244, 950)
for i, (a_, b_, col) in enumerate([("Uncalibrated", "SSD (lossless)", CLAY_LT),
                                    ("Move failure", "stop + log", CLAY),
                                    ("Lossy codecs", "gated off (primary)", "#94A3B8")]):
    y = 290 + i * 64
    c.parts.append(f'<rect x="560" y="{y - 12}" width="12" height="12" rx="3" fill="{col}"/>')
    c.text(586, y, a_, size=12.5, weight=700, fill=INK)
    c.text(586, y + 18, b_, size=11, weight=400, fill=FAINT)
save(c, "arch_controller", note="Fallbacks: uncalibrated: SSD (lossless); movement failure: stop and log; lossy only if allowed. Diagram from source inspection.")

# ---- pipeline ----
c = Canvas(1000, 540)
header(c, "Benchmark and figure pipeline", "Raw results are read-only inputs at every stage")
steps = [("Experiments", "exp_*.py"), ("Raw data", "CSV · JSON"), ("Validate", "sha256 · n"),
         ("Stats", "bootstrap"), ("Figures", "mosaicfig"), ("Exports+QA", "PDF·SVG·PNG")]
xs = [110 + i * 158 for i in range(6)]
for i, ((t, sub), x) in enumerate(zip(steps, xs)):
    c.circle_node(x, 210, 40, t, stroke=INK, tsize=11.5)
    if i == 5:
        c.text(x - 10, 278, sub, size=10.5, weight=400, fill=FAINT, anchor="end")
    else:
        c.text(x, 278, sub, size=10.5, weight=400, fill=FAINT, anchor="middle")
    if i < 5:
        c.arrow([(x + 40, 210), (xs[i + 1] - 40, 210)], "data")
c.arrow([(870, 250), (870, 320), (520, 320), (520, 356)], "data")
c.pill(340, 356, 360, 58, "Paper + audit", "captions cite manifests", stroke=INK, tsize=13)
c.text(500, 470, "Integrity: raw results never edited · intervals never invented · failures never hidden",
       size=11.5, weight=400, fill=FAINT, anchor="middle")
save(c, "arch_pipeline", note="Integrity rule: never edit raw results, invent intervals, hide failed runs, or pass simulated data as measured. Diagram from source inspection.")
print("architecture set rebuilt (blog-reference style)")
