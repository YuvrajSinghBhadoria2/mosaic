"""C8 v2: re-measure missing calibration rows (int8/fp16/zlib restore at even
L, bs16) then refit per-block-term models on calibration ONLY and evaluate on
the stored Exp J held-out cells. No leakage: held-out actuals are the original
measurements; only coefficients are new. Writes exp_j_v2_*.json (new file)."""
from __future__ import annotations
import json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M, _lib, _F32P, TIER_COMP, CODEC_INT8, CODEC_FP16, CODEC_ZLIB
from exp_workload_shift import PARA_A

R = pathlib.Path("benchmarks/results")
KV = 46080


def timed_restore(s, L, codec, iters):
    tpb = s.tokens_per_block
    nb = L // tpb
    K = np.empty((tpb, s.kv_dim), dtype=np.float32); V = np.empty_like(K)
    samples = []
    for _ in range(iters):
        s.snapshot_active()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_move_block(s.h, 0, l, b, TIER_COMP, codec)
        t0 = time.perf_counter()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def main():
    ids = tokenize(MODEL_135M, PARA_A * 16)[:2048]
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/expj_v2")
    calib = {}
    try:
        s.new_sequence(0, ids); s.prefill(0); s.snapshot_active()
        for op, codec, iters in (("int8", CODEC_INT8, 10), ("fp16", CODEC_FP16, 10), ("zlib", CODEC_ZLIB, 5)):
            pts = []
            for L in (64, 256, 1024):
                t = timed_restore(s, L, codec, iters)
                pts.append([L * KV, 30 * (L // 16), t])
                print(f"calib {op} L={L} t={t:.4f}s", flush=True)
            calib[op] = pts
    finally:
        s.close()
    # fit a*bytes + b*nblocks per op on calibration only
    rates = {}
    for op, pts in calib.items():
        A = np.array([[b, n] for b, n, _ in pts], dtype=float)
        y = np.array([t for _, _, t in pts], dtype=float)
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        rates[op] = (float(coef[0]), float(coef[1]))
    # ssd/recompute v2 rates from stored calibration (already per-block/quadratic)
    J = json.loads((R / "exp_j_20261212_180745.json").read_text())
    metrics = {}
    for op in ("int8", "fp16", "zlib"):
        if op not in rates:
            continue
        a, b = rates[op]
        cells = [h for h in J["heldout_cells"] if h["op"] == op]
        errs, biases = [], []
        for h in cells:
            pred = a * (h["L"] * KV) + b * (30 * (h["L"] // h["block"]))
            errs.append(abs(pred - h["actual_s"]) / h["actual_s"])
            biases.append((pred - h["actual_s"]) / h["actual_s"])
        metrics[op] = {"MAPE_pct_v2": statistics.mean(errs) * 100, "bias_pct_v2": statistics.mean(biases) * 100,
                       "n": len(cells), "MAPE_pct_v1": J["metrics"][op]["MAPE_pct"], "bias_pct_v1": J["metrics"][op]["bias_pct"]}
        print(f"{op}: v2 MAPE={metrics[op]['MAPE_pct_v2']:.1f}% bias={metrics[op]['bias_pct_v2']:+.1f}% (v1 {J['metrics'][op]['MAPE_pct']:.1f}% / {J['metrics'][op]['bias_pct']:+.1f}%)")
    out = {"calibration_remeasured": calib, "rates_v2": {k: list(v) for k, v in rates.items()},
           "metrics_v2": metrics, "v1_metrics": J["metrics"],
           "note": "v2 form t=a*bytes+b*n_blocks fit on (re-measured) calibration rows only; evaluated on stored held-out cells from exp_j_180745. SSD/recompute v2 unchanged (form already included per-block/quadratic terms; see analysis_c9_c8v2.json)."}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (R / f"exp_j_v2_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote benchmarks/results/exp_j_v2_{ts}.json")


if __name__ == "__main__":
    main()
