"""Architecture diagram set (SVG-native rebuild of fig08).
Components verified against implementation sources (see manifests)."""
from __future__ import annotations
import hashlib, json, pathlib, sys, time
sys.path.insert(0, "research/figures/scripts")
from mosaicfig.svgkit import Canvas, INK, TEAL, STEEL, SLATE, FILL, VERMILION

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
                "research/figures/scripts/mosaicfig/svgkit.py"):
        p = ROOT / rel
        sources.append({"path": rel, "sha256": sha(p), "bytes": p.stat().st_size})
    script_p = pathlib.Path(__file__).resolve()
    man = {"figure": stem, "kind": "architecture",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": script_p.name, "script_sha256": sha(script_p),
           "sources": sources, "png_dpi": 600,
           "renderer": "hand-authored SVG (mosaicfig/svgkit.py) -> CairoSVG",
           "note": note, "data_availability": "DIAGRAM (source inspection; no experimental data)"}
    (FIGROOT / "manifests" / f"{stem}_manifest.json").write_text(json.dumps(man, indent=2))
    print(f"saved {stem}")


def header(c, t, s):
    c.text(28, 34, t, cls="title", anchor="start", size=20)
    c.text(28, 58, s, cls="sub", anchor="start", size=12)


# ---- system ----
c = Canvas(1000, 520)
header(c, "MOSAIC system components", "Solid = KV data flow · dashed teal = control · dashed grey = feedback")
c.zone(24, 76, 952, 120, "HARNESS + KERNEL")
c.box(44, 116, 280, 64, "Driver / benchmarks", ["decode · switching"], stroke=SLATE)
c.box(380, 116, 280, 64, "Torchless kernel", ["AVX2 decode · KV window"], stroke=INK, fill=FILL)
c.box(716, 116, 240, 64, "libmosaic (C ABI)", ["capi.cpp"], stroke=INK)
c.arrow([(324, 148), (380, 148)], "data")
c.arrow([(660, 148), (716, 148)], "control")
c.zone(24, 212, 952, 130, "MOSAIC CORE")
c.box(44, 250, 260, 72, "Block manager", ["accounting · lifecycle"], stroke=TEAL)
c.box(370, 250, 280, 72, "Controller", ["cost model · budget"], stroke=INK)
c.box(716, 250, 240, 72, "HwInfo / Pressure", ["cpuid · sysctl"], stroke=SLATE)
c.arrow([(600, 180), (600, 210), (240, 210), (240, 246)], "data", label="KV blocks", lx=300, ly=204)
c.arrow([(304, 286), (370, 286)], "control")
c.arrow([(650, 286), (716, 286)], "feedback")
c.zone(24, 358, 952, 130, "TIERS")
c.band(44, 392, 220, 72, "RAM", "resident", SLATE)
c.band(284, 392, 220, 72, "Compressed", "codec blob", STEEL)
c.band(524, 392, 220, 72, "SSD", "file + crc32", TEAL)
c.band(764, 392, 192, 72, "Dropped", "replay", "#9AA3AD")
for x in (174, 394, 634, 860):
    c.arrow([(x, 322), (x, 388)], "control" if x != 174 else "data")
save(c, "arch_system")

# ---- lifecycle ----
c = Canvas(1000, 520)
header(c, "KV block lifecycle", "Sealed once (token range complete) · immutable thereafter")
c.zone(24, 90, 952, 180, "PLACEMENT STATES")
for i, (t, s_, col) in enumerate([("RAM", "put_block", SLATE), ("Compressed RAM", "codec blob", STEEL),
                                  ("SSD", "file + crc32", TEAL), ("DROPPED", "tokens retained", "#9AA3AD")]):
    c.box(44 + i * 238, 140, 210, 84, t, [s_], stroke=col, tsize=13)
    if i < 3:
        c.arrow([(254 + i * 238, 182), (278 + i * 238, 182)], "control" if i > 0 else "data")
c.box(330, 330, 340, 76, "Materialize on demand", ["decompress · read · replay"], stroke=INK)
c.arrow([(860, 224), (860, 300), (680, 300), (680, 330)], "data", label="restore", lx=700, ly=292)
c.arrow([(150, 224), (150, 368), (330, 368)], "data", label="copy", lx=160, ly=340)
save(c, "arch_lifecycle", note="Guards: drop requires retained token ids; SSD read verifies crc32; corrupt/missing: replay or hard error (never silent data). Diagram from source inspection.")

# ---- controller pipeline ----
c = Canvas(1000, 520)
header(c, "Adaptive controller pipeline", "Single-pass ranking (v2) · min-residency hysteresis · lossless-first")
steps = [("Observe", ["pressure", "access ticks"]), ("Predict", ["EMA rates", "per byte / token"]),
         ("Rank", ["restore cost", "per byte freed"]), ("Demote", ["until accounted", "≤ budget"]),
         ("Execute", ["compress · SSD", "write · drop"]), ("Log + learn", ["decision CSV", "EMA update"])]
for i, (t, subs) in enumerate(steps):
    x = 36 + i * 158
    c.box(x, 150, 140, 110, t, subs, stroke=TEAL if i < 5 else INK, tsize=13)
    if i < 5:
        c.arrow([(x + 140, 205), (x + 158, 205)], "control")
c.arrow([(880, 260), (880, 330), (115, 330), (115, 264)], "feedback", label="measured times recalibrate rates", lx=430, ly=322)
save(c, "arch_controller", note="Fallbacks: uncalibrated: SSD (lossless); movement failure: stop and log; lossy only if allowed. Diagram from source inspection.")

# ---- benchmark pipeline ----
c = Canvas(1000, 520)
header(c, "Benchmark and figure pipeline", "Raw results are read-only inputs at every stage")
steps = [("Experiments", ["exp_*.py"]), ("Raw data", ["CSV / JSON"]),
         ("Validation", ["medians · sha256"]), ("Statistics", ["bootstrap · tests"]),
         ("Figures", ["mosaicfig"]), ("Exports + QA", ["PDF/SVG/PNG", "manifests"])]
for i, (t, subs) in enumerate(steps):
    x = 36 + i * 158
    c.box(x, 150, 140, 110, t, subs, stroke=STEEL if i < 4 else INK, tsize=12.5)
    if i < 5:
        c.arrow([(x + 140, 205), (x + 158, 205)], "data")
c.box(330, 330, 340, 76, "Paper + audit", ["captions cite manifests", "negative results retained"], stroke=INK)
c.arrow([(880, 260), (880, 300), (670, 300), (670, 330)], "data")
save(c, "arch_pipeline", note="Integrity rule: never edit raw results, invent intervals, hide failed runs, or pass simulated data as measured. Diagram from source inspection.")
print("architecture set rebuilt (SVG-native)")
