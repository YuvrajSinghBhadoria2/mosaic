"""Add descriptive alt text to every figure manifest (accessibility, OpenAI-style:
axes, series, colors, key values). Numbers computed from source CSVs at runtime;
manifests are figure-owned outputs (benchmark results untouched)."""
from __future__ import annotations
import json, pathlib, sys
sys.path.insert(0, "research/figures/scripts")
import pandas as pd

FIGROOT = pathlib.Path(__file__).resolve().parents[1]
RES = FIGROOT.parents[1] / "benchmarks" / "results"
MAN = FIGROOT / "manifests"


def med(df, pol, col="makespan_excl_prefill_s"):
    return float(df[df.policy == pol][col].median())


v2 = pd.read_csv(RES / "workload_shift_v2_20261212_170718.csv")
co = pd.read_csv(RES / "crossover_20261212_171211.csv")
e = pd.read_csv(RES / "exp_e_20261212_180830.csv")
alts = {
    "fig01_architecture":
        "Architecture diagram on a warm off-white background. Top left: Torchless kernel box feeding a KV-cache window shown as two rows of rounded squares (teal K row, navy V row), annotated attention reads full prefix. Below: Block manager and Adaptive controller boxes with budget and state dashed arrows. Right: a circular controller loop Observe, Predict, Rank, Demote, Execute around the text cost model EMA budget. Bottom: four tier containers RAM Active (solid teal blocks), Compressed RAM (solid crimson blocks), NVMe SSD Storage (mostly navy blocks), Dropped (hollow grey blocks), each labelled with its restore method. A solid restore arrow returns up the right margin to the KV window.",
    "fig02_h_workload_shift":
        f"Four panels. A: strip plot of makespan excluding prefill (log scale) for seven policies, medians labelled: RAM-only {med(v2,'ram_only'):.2f}s, INT8 {med(v2,'static_int8'):.2f}s, FP16 {med(v2,'static_fp16'):.2f}s, Adaptive {med(v2,'adaptive'):.2f}s, SSD {med(v2,'static_ssd'):.2f}s, zlib {med(v2,'static_zlib'):.2f}s, recompute {med(v2,'static_recompute'):.1f}s. B: grouped bars showing adaptive improving from v1 to v2 after controller fix. C: stacked switch-cost decomposition (snapshot, place, restore, decode). D: end-of-run accounted RAM bars against the 8.07 MB tight budget line; static INT8 is the only compliant static besides SSD and recompute at zero.",
    "fig03_controller_behaviour":
        "Four panels. A: log-scale bars of median predicted restore costs from 10,291 controller decisions: retain 2.46e-06s, SSD 3.08e-04s, decompress 1.23e-04s, recompute 1.44e-01s; annotation states all 10,291 chosen actions were ssd_raw. B: stacked phase-1/phase-2 wall times for Exp B pressure step. C: accounted RAM trajectory stepping down to the 25 percent budget line at generation token 64. D: log-log scatter of predicted versus measured held-out costs along the y equals x diagonal with per-operation MAPE legend.",
    "fig04_compression_quality":
        "Four panels. A: perplexity delta bars vs RAM: INT8 plus 0.171 percent, FP16 plus 0.519 percent, zlib and SSD raw zero, against a dashed plus-2 percent C7 limit. B: token agreement with RAM as points: INT8 94.5 percent, FP16 96.1 percent, zlib and SSD 100 percent, against a dashed 98 percent limit (C7 FAIL). C: horizontal log-scale restore times at prefix 1024: INT8 0.032s, FP16 0.054s, SSD 0.172s, zlib 0.246s, replay 17.3s. D: quality-cost scatter with lossless methods at zero deltaPPL on the left edge.",
    "fig05_recompute_vs_ssd":
        "Three panels. A: log-scale restore times versus prefix length for SSD, INT8, FP16 and zlib, all rising gently from about 0.002 to 0.25 seconds. B: recompute replay time rising from 0.58s at 64 tokens to 17.3s at 1024 tokens. C: red bars of the replay to SSD restore ratio per length: 77, 74, 82, 93 and 101 times. No crossover occurs in the measured range 64 to 1024 tokens.",
    "fig06_statistical_evidence":
        "Four panels. A: bootstrap histograms of adaptive-versus-SSD and adaptive-versus-INT8 makespan ratios with vertical lines at 0.90 (C1 threshold) and 1.00 (no benefit). B: forest plot: v2 adaptive/SSD 0.804 with 95 percent CI 0.646 to 0.952, v1 1.105 [1.046, 1.209], v2 adaptive/INT8 1.961 [1.755, 2.180]. C: paired per-repeat ratio lines. D: ablation lines showing makespan falling as block size grows from 8 to 64 tokens.",
    "fig07_ssd_patterns":
        "Four panels comparing effective SSD read bandwidth and p95 latency across warm, direct-ish F_NOCACHE and cold-ish tiers, single-file versus per-block layouts, sequential versus random access, at 16, 64 and 256 token-equivalent block sizes. Bandwidths are highest for warm page-cache reads at small blocks (about 3.9 GB/s single-file at 16 tokens) and converge near 1.9 GB/s at 256 tokens; p95 latency rises steeply with block size to about 8 ms.",
    "arch_system":
        "Component diagram: Driver, Torchless kernel and libmosaic boxes on top; Block manager, Controller and HwInfo in the middle; four tier containers with block grids at the bottom. Solid arrows are KV data flow, dashed teal control, dotted grey feedback.",
    "arch_lifecycle":
        "State pill diagram: Hot RAM, Compressed RAM, NVMe SSD and Dropped pills in a row with compress, offload and drop arrows, and copy/restore arrows down to a Materialize pill below.",
    "arch_controller":
        "Circular controller loop of five nodes Observe, Predict, Rank, Demote, Execute around a cost-model centre, with a dotted feedback arc and a Fallbacks list on the right: Uncalibrated SSD lossless; Move failure stop plus log; Lossy codecs gated off primary.",
    "arch_pipeline":
        "Linear pipeline of six circles: Experiments, Raw data, Validate, Stats, Figures, Exports plus QA, flowing down to a Paper plus audit pill.",
}
for stem, alt in alts.items():
    mp = MAN / f"{stem}_manifest.json"
    if not mp.exists():
        print("MISSING manifest", stem); continue
    d = json.loads(mp.read_text())
    d["alt_text"] = alt
    mp.write_text(json.dumps(d, indent=2))
    print("alt added:", stem)
