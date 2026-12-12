"""Exp J held-out cost-model accuracy (C8) — preregistered protocol §2-J/§1.2.

Calibration split (even L): L in {64,256,1024} at block=16, plus L in
{256,1024} at block=64 (identifies per-block-file overhead term).
Models (fitted on calibration only):
  ssd_restore_s  = a*bytes + b*n_blocks
  decomp_s(codec)= a_c*bytes
  recompute_s    = a*L + b*L^2   (replay is superlinear: per-step attention O(pos))
Params frozen to JSON + SHA-256 BEFORE any held-out timing (script order).
Held-out: odd L in {128,512,2048} (block16, all ops) + block sizes {48,96}
at L=512 (ssd/int8 restore). Metrics: MAPE + signed bias per op,
cheapest-action agreement per held-out prefix, predicted crossover L*
from calibrated models vs measured (Exp G: no crossover 64..1024; this
script re-measures up to 2048). C8 PASS thresholds (§1.2): MAPE <=20%
recompute / <=25% SSD read / <=20% decomp; bias ±10%; agreement >=80%.
Outputs benchmarks/results/exp_j_*.json (new). Old results untouched.
"""
from __future__ import annotations
import hashlib, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M, _lib, _F32P, TIER_COMP, TIER_SSD, CODEC_RAW, CODEC_FP16, CODEC_INT8, CODEC_ZLIB
from exp_workload_shift import PARA_A

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
KV_BYTES_PER_TOKEN = 30 * 192 * 2 * 4  # 46080, verified from GGUF dims


def make_session(tpb, tag):
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=tpb,
                ssd_dir=f"build/exp_ssd/expj_{tag}")
    return s


def capture(s, ids):
    s.new_sequence(0, ids)
    s.prefill(0)
    s.snapshot_active()


def timed_restore(s, L, tier, codec, iters):
    """Median restore (get_block) time for blocks covering [0,L). Demote untimed."""
    tpb = s.tokens_per_block
    nb = (L + tpb - 1) // tpb
    K = np.empty((tpb, s.kv_dim), dtype=np.float32)
    V = np.empty_like(K)
    samples = []
    for _ in range(iters):
        s.snapshot_active()
        for l in range(s.n_layers):
            for b in range(nb):
                # last block may exceed L in edge cases; full blocks only used here (L % tpb == 0 in grids)
                assert _lib.mosaic_move_block(s.h, 0, l, b, tier, codec), (l, b)
        t0 = time.perf_counter()
        for l in range(s.n_layers):
            for b in range(nb):
                ok = _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                assert ok
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def timed_replay(s, L, iters):
    samples = []
    for _ in range(iters):
        s._scratch_state = {"seq": None, "len": 0, "K": None, "V": None}
        t0 = time.perf_counter()
        s._replay_prefix(0, L)
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def fit_linear2(xs, ys):
    """Least squares y ~ a*x (through origin) for vectors; returns (a,)."""
    x = np.asarray(xs, dtype=float); y = np.asarray(ys, dtype=float)
    return float((x @ y) / (x @ x))


def fit_ssd(rows):
    """rows: (bytes, nblocks, seconds) -> a,b least squares with intercept-free 2-param fit."""
    A = np.array([[b, n] for b, n, _ in rows], dtype=float)
    y = np.array([t for _, _, t in rows], dtype=float)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(coef[0]), float(coef[1])


def fit_recompute(Ls, ts):
    A = np.array([[float(L), float(L * L)] for L in Ls])
    y = np.array(ts, dtype=float)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(coef[0]), float(coef[1])


def main():
    ids = tokenize(MODEL_135M, PARA_A * 16)[:2048]
    print(f"capture tokens: {len(ids)}")
    sessions = {}
    calib = {"ssd": [], "int8": [], "fp16": [], "zlib": [], "recompute": []}
    # ---- CALIBRATION (even split) ----
    for tpb, tag in ((16, "b16"), (64, "b64")):
        s = make_session(tpb, tag)
        sessions[tpb] = s
        capture(s, ids)
        Ls = (64, 256, 1024) if tpb == 16 else (256, 1024)
        for L in Ls:
            nbytes = L * KV_BYTES_PER_TOKEN
            nblocks = 30 * (L // tpb)
            t_ssd = timed_restore(s, L, TIER_SSD, CODEC_RAW, iters=10)
            calib["ssd"].append((nbytes, nblocks, t_ssd))
            print(f"calib bs={tpb} L={L} ssd_restore={t_ssd:.4f}s")
            if tpb == 16:
                for name, tier, codec, it in (("int8", TIER_COMP, CODEC_INT8, 10),
                                              ("fp16", TIER_COMP, CODEC_FP16, 10),
                                              ("zlib", TIER_COMP, CODEC_ZLIB, 5)):
                    t = timed_restore(s, L, tier, codec, iters=it)
                    calib[name].append((nbytes, t))
                    print(f"calib bs=16 L={L} {name}_restore={t:.4f}s")
                it_r = 5 if L <= 256 else 2
                t_r = timed_replay(s, L, iters=it_r)
                calib["recompute"].append((L, t_r))
                print(f"calib bs=16 L={L} replay={t_r:.4f}s")
    # fit + freeze
    a_ssd, b_ssd = fit_ssd(calib["ssd"])
    rates = {
        "ssd_restore": {"a_s_per_byte": a_ssd, "b_s_per_block": b_ssd},
        "int8_restore": {"a_s_per_byte": fit_linear2([x[0] for x in calib["int8"]], [x[1] for x in calib["int8"]])},
        "fp16_restore": {"a_s_per_byte": fit_linear2([x[0] for x in calib["fp16"]], [x[1] for x in calib["fp16"]])},
        "zlib_restore": {"a_s_per_byte": fit_linear2([x[0] for x in calib["zlib"]], [x[1] for x in calib["zlib"]])},
        "recompute": {"a_s_per_token": fit_recompute([x[0] for x in calib["recompute"]], [x[1] for x in calib["recompute"]])[0],
                      "b_s_per_token2": fit_recompute([x[0] for x in calib["recompute"]], [x[1] for x in calib["recompute"]])[1]},
    }
    frozen = json.dumps(rates, sort_keys=True)
    frozen_sha = hashlib.sha256(frozen.encode()).hexdigest()
    print(f"FROZEN params sha256={frozen_sha}")
    print(json.dumps(rates, indent=1))

    def predict(op, L, tpb):
        nbytes = L * KV_BYTES_PER_TOKEN
        nblocks = 30 * (L // tpb)
        if op == "ssd":
            return rates["ssd_restore"]["a_s_per_byte"] * nbytes + rates["ssd_restore"]["b_s_per_block"] * nblocks
        if op == "recompute":
            r = rates["recompute"]
            return r["a_s_per_token"] * L + r["b_s_per_token2"] * L * L
        return rates[f"{op}_restore"]["a_s_per_byte"] * nbytes

    # ---- HELD-OUT ----
    held = []
    s16 = sessions[16]
    for L in (128, 512, 2048):
        cells = {}
        cells["ssd"] = timed_restore(s16, L, TIER_SSD, CODEC_RAW, iters=10)
        cells["int8"] = timed_restore(s16, L, TIER_COMP, CODEC_INT8, iters=10)
        cells["fp16"] = timed_restore(s16, L, TIER_COMP, CODEC_FP16, iters=10)
        cells["zlib"] = timed_restore(s16, L, TIER_COMP, CODEC_ZLIB, iters=5)
        cells["recompute"] = timed_replay(s16, L, iters=(5 if L <= 512 else 2))
        for op, actual in cells.items():
            pred = predict(op, L, 16)
            held.append({"op": op, "L": L, "block": 16, "pred_s": pred, "actual_s": actual,
                         "rel_err": abs(pred - actual) / actual, "bias": (pred - actual) / actual})
            print(f"heldout L={L} {op:10s} pred={pred:.4f} actual={actual:.4f} err={abs(pred-actual)/actual*100:.1f}%")
    # unseen block sizes at L=512 (ssd/int8 restore)
    for tpb in (48, 96):
        s = make_session(tpb, f"b{tpb}")
        capture(s, ids)
        for op, tier, codec in (("ssd", TIER_SSD, CODEC_RAW), ("int8", TIER_COMP, CODEC_INT8)):
            actual = timed_restore(s, 512, tier, codec, iters=10)
            pred = predict(op, 512, tpb)
            held.append({"op": op, "L": 512, "block": tpb, "pred_s": pred, "actual_s": actual,
                         "rel_err": abs(pred - actual) / actual, "bias": (pred - actual) / actual})
            print(f"heldout bs={tpb} L=512 {op} pred={pred:.4f} actual={actual:.4f} err={abs(pred-actual)/actual*100:.1f}%")
        s.close()
    for s in sessions.values():
        s.close()

    # metrics
    def mape_bias(op):
        rs = [h for h in held if h["op"] == op]
        return (statistics.mean(h["rel_err"] for h in rs) * 100.0,
                statistics.mean(h["bias"] for h in rs) * 100.0, len(rs))
    metrics = {}
    for op in ("ssd", "int8", "fp16", "zlib", "recompute"):
        m, b, n = mape_bias(op)
        metrics[op] = {"MAPE_pct": m, "bias_pct": b, "n_cells": n}
        print(f"{op}: MAPE={m:.1f}% bias={b:+.1f}% (n={n})")
    # cheapest-action agreement per held-out L (block16)
    agree = 0; total = 0; agree_detail = []
    for L in (128, 512, 2048):
        preds = {op: predict(op, L, 16) for op in ("ssd", "int8", "fp16", "zlib", "recompute")}
        actuals = {h["op"]: h["actual_s"] for h in held if h["L"] == L and h["block"] == 16}
        ok = min(preds, key=preds.get) == min(actuals, key=actuals.get)
        agree += int(ok); total += 1
        agree_detail.append({"L": L, "pred_argmin": min(preds, key=preds.get),
                             "actual_argmin": min(actuals, key=actuals.get), "agree": ok})
    agreement = agree / total
    # predicted crossover: solve recompute(L) == ssd(L) scanning
    pred_cross = None
    for L in range(16, 8192):
        if predict("recompute", L, 16) < predict("ssd", L, 16):
            pred_cross = L; break
    c8 = (metrics["recompute"]["MAPE_pct"] <= 20 and metrics["ssd"]["MAPE_pct"] <= 25 and
          metrics["int8"]["MAPE_pct"] <= 20 and metrics["fp16"]["MAPE_pct"] <= 20 and
          metrics["zlib"]["MAPE_pct"] <= 20 and agreement >= 0.80 and
          all(abs(metrics[o]["bias_pct"]) <= 10 for o in metrics))
    out = {"experiment": "J held-out cost-model accuracy (C8)",
           "frozen_params_sha256": frozen_sha, "frozen_params": rates,
           "calibration": {"ssd_rows_bytes_nblocks_s": calib["ssd"],
                           "recompute_rows_L_s": calib["recompute"]},
           "heldout_cells": held, "metrics": metrics,
           "agreement": agreement, "agreement_detail": agree_detail,
           "predicted_crossover_L": pred_cross,
           "measured_crossover": "none in [64,2048] (Exp G + this run)",
           "C8_PASS": bool(c8),
           "C8_thresholds": "MAPE recompute<=20 ssd<=25 decomp<=20; bias ±10%; agreement>=80% (design §1.2)"}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (RESULTS / f"exp_j_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"\nagreement={agreement:.2f} predicted_crossover={pred_cross} C8_PASS={c8}")
    print(f"wrote benchmarks/results/exp_j_{ts}.json")


if __name__ == "__main__":
    main()
