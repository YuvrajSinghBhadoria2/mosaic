"""RES-01 / Exp J v4: fresh grid measurement + multi-form held-out comparison.

Motivation: C8 FAILED under v1 (per-byte decomp, per-block ssd, quadratic
recompute), v2 (bs16-only per-block decomp refit) and v3 (bs16+bs64 per-block
decomp) — v3 made decomp held-out Worse (int8 bias +22.7% -> -27.0%).
This script measures a fresh calibration/held-out grid ONCE, then fits
candidate forms on CALIBRATION CELLS ONLY and evaluates on held-out cells:
  F0 per-byte:            t = a*bytes
  F1 per-byte+per-block:  t = a*bytes + b*n_blocks
  F2 per-byte+per-row:    t = a*bytes + c*rows        (rows = 2*L)
  F3 per-byte+block+row:  t = a*bytes + b*n_blocks + c*rows
  recompute: G0 a*L  vs  G1 a*L + b*L^2
Ops: ssd (TIER_SSD/RAW), int8/fp16/zlib (TIER_COMP), recompute (replay).
Thresholds (preregistered, unchanged): MAPE recompute<=20 ssd<=25 decomp<=20;
bias ±10%; cheapest-action agreement >=80%. Outputs new exp_j_v4_*.json only.
Run: python3 benchmarks/exp_j_v4.py [--iters-calib 7] [--iters-held 7]
"""
from __future__ import annotations
import argparse, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M, _lib, _F32P, TIER_COMP, TIER_SSD, CODEC_RAW, CODEC_FP16, CODEC_INT8, CODEC_ZLIB
from exp_workload_shift import PARA_A

R = pathlib.Path("benchmarks/results"); R.mkdir(parents=True, exist_ok=True)
KV = 46080  # bytes/token fp32 (30 layers * 192 * 2 * 4)

def timed_restore(s, L, tier, codec, iters):
    tpb = s.tokens_per_block; nb = L // tpb
    K = np.empty((tpb, s.kv_dim), dtype=np.float32); V = np.empty_like(K)
    samples = []
    for _ in range(iters):
        s.snapshot_active()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_move_block(s.h, 0, l, b, tier, codec), (l, b)
        t0 = time.perf_counter()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)

def timed_replay(s, ids, L, iters):
    samples = []
    for _ in range(iters):
        s.fwd.reset(); t0 = time.perf_counter()
        for pos in range(L):
            s.fwd.step(int(ids[pos]), pos)
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)

def feats(L, bs):
    return {"bytes": float(L * KV), "nblocks": float(30 * (L // bs)), "rows": float(2 * L), "L": float(L)}

FORMS = {
    "F0_perbyte": lambda f: [f["bytes"]],
    "F1_perblock": lambda f: [f["bytes"], f["nblocks"]],
    "F2_perrow": lambda f: [f["bytes"], f["rows"]],
    "F3_block_row": lambda f: [f["bytes"], f["nblocks"], f["rows"]],
}
def fit_eval(cells):
    """cells: list of dicts with feats + t + split(calib/held). Returns per-form held metrics."""
    out = {}
    calib = [c for c in cells if c["split"] == "calib"]; held = [c for c in cells if c["split"] == "held"]
    for name, fn in FORMS.items():
        A = np.array([fn(c["f"]) for c in calib]); y = np.array([c["t"] for c in calib])
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        errs, biases = [], []
        for c in held:
            pred = float(np.dot(coef, fn(c["f"])))
            errs.append(abs(pred - c["t"]) / c["t"]); biases.append((pred - c["t"]) / c["t"])
        out[name] = {"coef": [float(x) for x in coef], "MAPE_pct": float(statistics.mean(errs) * 100),
                     "bias_pct": float(statistics.mean(biases) * 100), "n": len(held)}
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters-calib", type=int, default=7)
    ap.add_argument("--iters-held", type=int, default=7)
    args = ap.parse_args()
    ids = tokenize(MODEL_135M, PARA_A * 16)[:2048]
    ops = [("ssd", TIER_SSD, CODEC_RAW), ("int8", TIER_COMP, CODEC_INT8),
           ("fp16", TIER_COMP, CODEC_FP16), ("zlib", TIER_COMP, CODEC_ZLIB)]
    cells = {op: [] for op, _, _ in ops}
    calib_grid = [(16, 256), (16, 1024), (64, 256), (64, 1024)]
    held_grid = [(16, 128), (16, 512), (48, 512), (96, 512)]
    for bs, L in calib_grid + held_grid:
        split = "calib" if (bs, L) in calib_grid else "held"
        iters = args.iters_calib if split == "calib" else args.iters_held
        s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=bs, ssd_dir=f"build/exp_ssd/expjv4_b{bs}")
        try:
            s.new_sequence(0, ids); s.prefill(0); s.snapshot_active()
            for op, tier, codec in ops:
                t = timed_restore(s, L, tier, codec, iters)
                cells[op].append({"split": split, "L": L, "block": bs, "f": feats(L, bs), "t": t})
                print(f"{split} {op} bs={bs} L={L} t={t:.4f}s", flush=True)
            if bs == 16 and L in (256, 1024, 128, 512):
                tr = timed_replay(s, ids, L, 3)
                cells.setdefault("recompute", []).append({"split": split, "L": L, "block": bs, "f": feats(L, bs), "t": tr})
                print(f"{split} recompute L={L} t={tr:.4f}s", flush=True)
        finally:
            s.close()
    # recompute L=2048 held-out (bs16) on its own session
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/expjv4_b16")
    try:
        s.new_sequence(0, ids); s.prefill(0)
        tr = timed_replay(s, ids, 2048, 3)
        cells.setdefault("recompute", []).append({"split": "held", "L": 2048, "block": 16, "f": feats(2048, 16), "t": tr})
        print(f"held recompute L=2048 t={tr:.4f}s", flush=True)
    finally:
        s.close()

    results = {}
    for op, tier, codec in ops:
        results[op] = fit_eval(cells[op])
    # recompute forms G0/G1
    rc = cells.get("recompute", [])
    calib = [c for c in rc if c["split"] == "calib"]; held = [c for c in rc if c["split"] == "held"]
    rec_out = {}
    for name, fn in {"G0_linear": lambda f: [f["L"]], "G1_quadratic": lambda f: [f["L"], f["L"] * f["L"]]}.items():
        A = np.array([fn(c["f"]) for c in calib]); y = np.array([c["t"] for c in calib])
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        errs = [abs(float(np.dot(coef, fn(c["f"]))) - c["t"]) / c["t"] for c in held]
        biases = [(float(np.dot(coef, fn(c["f"]))) - c["t"]) / c["t"] for c in held]
        rec_out[name] = {"coef": [float(x) for x in coef], "MAPE_pct": float(statistics.mean(errs) * 100),
                         "bias_pct": float(statistics.mean(biases) * 100), "n": len(held)}
    results["recompute"] = rec_out

    # cheapest-action agreement per form at bs16 held-out L in {128,512,2048}
    agree = {}
    for form in list(FORMS) + ["G1_quadratic"]:
        agree_ct, total = 0, 0
        for L in (128, 512):
            preds, actuals = {}, {}
            for op, _, _ in ops:
                cell = next(c for c in cells[op] if c["split"] == "held" and c["L"] == L and c["block"] == 16)
                actuals[op] = cell["t"]
                coef = results[op][form]["coef"] if form in results[op] else None
                if coef is not None:
                    preds[op] = float(np.dot(coef, FORMS[form](cell["f"])))
            cell = next(c for c in rc if c["split"] == "held" and c["L"] == L)
            actuals["recompute"] = cell["t"]
            gform = "G1_quadratic" if form == "G1_quadratic" else "G0_linear"
            preds["recompute"] = float(np.dot(rec_out[gform]["coef"], [L] if gform == "G0_linear" else [L, L * L]))
            if preds and min(preds, key=preds.get) == min(actuals, key=actuals.get):
                agree_ct += 1
            total += 1
        agree[form] = agree_ct / total if total else None

    print("\n=== held-out metrics per form ===")
    for op in results:
        for form, m in results[op].items():
            print(f"{op:10s} {form:14s} MAPE={m['MAPE_pct']:6.2f}% bias={m['bias_pct']:+6.2f}% n={m['n']}")
    print("agreement:", agree)
    ts = time.strftime("%Y%m%d_%H%M%S")
    out = {"experiment": "Exp J v4 (RES-01)", "cells": {k: v for k, v in cells.items()},
           "form_metrics": results, "agreement": agree,
           "thresholds": "MAPE recompute<=20 ssd<=25 decomp<=20; bias ±10%; agreement>=80% (preregistered, unchanged)",
           "note": "Fits on calibration cells only (bs16/64 even L); held-out = odd L + bs48/96. Fresh measurements; historical exp_j JSON untouched."}
    (R / f"exp_j_v4_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote {R}/exp_j_v4_{ts}.json")

if __name__ == "__main__":
    main()
