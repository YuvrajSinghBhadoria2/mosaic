"""C8 v3: proper calibration with varied block sizes (identifies per-block term).
Re-measures int8/fp16/zlib restore at bs16 AND bs64 (L in {256,1024}), fits
t = a*bytes + b*n_blocks on calibration only, evaluates on stored Exp J
held-out cells (odd L + bs48/96). Comparison vs v1 (per-byte) and v2 (bs16-only
per-block fit, collinear). Writes exp_j_v3_*.json (new file)."""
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
    calib = {}
    for tpb in (16, 64):
        s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=tpb,
                    ssd_dir=f"build/exp_ssd/expj_v3_b{tpb}")
        try:
            s.new_sequence(0, ids); s.prefill(0); s.snapshot_active()
            for op, codec, iters in (("int8", CODEC_INT8, 10), ("fp16", CODEC_FP16, 10), ("zlib", CODEC_ZLIB, 5)):
                pts = calib.setdefault(op, [])
                for L in (256, 1024):
                    t = timed_restore(s, L, codec, iters)
                    pts.append([L * KV, 30 * (L // tpb), t])
                    print(f"calib {op} bs={tpb} L={L} t={t:.4f}s", flush=True)
        finally:
            s.close()
    rates = {}
    for op, pts in calib.items():
        A = np.array([[b, n] for b, n, _ in pts], dtype=float)
        y = np.array([t for _, _, t in pts], dtype=float)
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        rates[op] = (float(coef[0]), float(coef[1]))
    J = json.loads((R / "exp_j_20261212_180745.json").read_text())
    V2 = json.loads(sorted(R.glob("exp_j_v2_*.json"))[-1].read_text())
    metrics = {}
    for op in ("int8", "fp16", "zlib"):
        a, b = rates[op]
        cells = [h for h in J["heldout_cells"] if h["op"] == op]
        errs, biases = [], []
        for h in cells:
            pred = a * (h["L"] * KV) + b * (30 * (h["L"] // h["block"]))
            errs.append(abs(pred - h["actual_s"]) / h["actual_s"])
            biases.append((pred - h["actual_s"]) / h["actual_s"])
        metrics[op] = {"MAPE_pct_v3": statistics.mean(errs) * 100, "bias_pct_v3": statistics.mean(biases) * 100,
                       "n": len(cells), "MAPE_pct_v1": J["metrics"][op]["MAPE_pct"],
                       "MAPE_pct_v2": V2["metrics_v2"][op]["MAPE_pct_v2"] if op in V2.get("metrics_v2", {}) else None}
        print(f"{op}: v3 MAPE={metrics[op]['MAPE_pct_v3']:.1f}% bias={metrics[op]['bias_pct_v3']:+.1f}% (v1 {metrics[op]['MAPE_pct_v1']:.1f}%, v2 {metrics[op]['MAPE_pct_v2']})")
    out = {"calibration": calib, "rates_v3": {k: list(v) for k, v in rates.items()},
           "metrics_v3": metrics,
           "note": "v3 fit on bs16+bs64 calibration only (identifiable a,b split); evaluated on stored exp_j held-out cells. SSD/recompute v3 not refit (stored calibration lacks bs64 cells for int8-class ops; ssd v1 already per-block)."}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (R / f"exp_j_v3_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote benchmarks/results/exp_j_v3_{ts}.json")


if __name__ == "__main__":
    main()
