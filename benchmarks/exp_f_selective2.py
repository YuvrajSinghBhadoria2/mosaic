"""Selective quantization v2 (v1.1 investigation): error-ranked hybrids.
Arms (same span/method as exp_f_selective):
- int8_Konly80: 80% blocks INT8-K + FP32-V; worst-error 20% blocks FP16 both.
- int8_err20: worst-error 20% blocks FP32; remaining 80% full INT8.
Error ranking by per-block INT8 reconstruction MSE (measured in-arm).
C7 pass requires dPPL<=+2% AND argmax-vs-RAM >=251/256. No pass claimed otherwise."""
from __future__ import annotations
import json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from exp_f_ppl import load_eval_ids, logprob
from mosaic_driver import Session, MODEL_135M, _lib, _F32P, TIER_COMP, CODEC_INT8, CODEC_FP16

RESULTS = pathlib.Path("benchmarks/results")


def run_arm(ids, arm, ram_preds):
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir=f"build/exp_ssd/pplsel2_{arm}")
    try:
        s.new_sequence(0, ids[:1792])
        s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        s.seqs[0]["len"] = 1792; s.active = 0
        t0 = time.perf_counter()
        s.snapshot_active()
        blocks = [(l, b) for l in range(s.n_layers) for b in range(112)]
        K = np.empty((16, s.kv_dim), dtype=np.float32); V = np.empty_like(K)
        orig = {}
        for (l, b) in blocks:
            assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
            orig[(l, b)] = (K.copy(), V.copy())
        # int8 dequantized
        deq8 = {}
        for (l, b) in blocks:
            assert _lib.mosaic_move_block(s.h, 0, l, b, TIER_COMP, CODEC_INT8)
        for (l, b) in blocks:
            assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
            deq8[(l, b)] = (K.copy(), V.copy())
        # fp16 dequantized for protection pool
        deq16 = {}
        for (l, b) in blocks:
            assert _lib.mosaic_move_block(s.h, 0, l, b, TIER_COMP, CODEC_FP16)
        for (l, b) in blocks:
            assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
            deq16[(l, b)] = (K.copy(), V.copy())
        # per-block int8 error (MSE over K+V)
        errs = {}
        for (l, b) in blocks:
            K0, V0 = orig[(l, b)]; Kd, Vd = deq8[(l, b)]
            errs[(l, b)] = float(np.mean((K0 - Kd) ** 2) + np.mean((V0 - Vd) ** 2))
        worst = set(sorted(errs, key=errs.get, reverse=True)[: int(0.2 * len(blocks))])
        for (l, b) in blocks:
            K0, V0 = orig[(l, b)]; Kd, Vd = deq8[(l, b)]; Kf, Vf = deq16[(l, b)]
            if arm == "int8_Konly80":
                Kh, Vh = (Kf, Vf) if (l, b) in worst else (Kd, V0)
            elif arm == "int8_err20":
                Kh, Vh = (K0, V0) if (l, b) in worst else (Kd, Vd)
            else:
                raise ValueError(arm)
            s.fwd.kcache_array(l, s.cap, s.kv_dim)[b * 16:(b + 1) * 16] = Kh
            s.fwd.vcache_array(l, s.cap, s.kv_dim)[b * 16:(b + 1) * 16] = Vh
        rt = time.perf_counter() - t0
        nll = 0.0; preds = []
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            preds.append(int(np.argmax(logits)))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i); logits = s.fwd.logits().copy()
        agree = sum(1 for a, b in zip(preds, ram_preds) if a == b)
        return {"ppl": float(np.exp(nll / 256.0)), "argmax_vs_ram": agree, "roundtrip_s": rt}
    finally:
        s.close()


def main():
    ids, file_sha, _ = load_eval_ids()
    # RAM reference preds/PPL (deterministic; recompute for same-session comparability)
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/pplsel2_ram")
    try:
        s.new_sequence(0, ids[:1792]); s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        nll = 0.0; ram_preds = []
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            ram_preds.append(int(np.argmax(logits)))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i); logits = s.fwd.logits().copy()
        ram_ppl = float(np.exp(nll / 256.0))
    finally:
        s.close()
    print(f"ram PPL={ram_ppl:.4f} (prior measured 645.0343)")
    results = {"ram": {"ppl": ram_ppl, "argmax_vs_ram": 256, "delta_ppl_pct": 0.0}}
    for arm in ("int8_Konly80", "int8_err20"):
        r = run_arm(ids, arm, ram_preds)
        r["delta_ppl_pct"] = (r["ppl"] / ram_ppl - 1.0) * 100.0
        r["C7_pass"] = bool(r["delta_ppl_pct"] <= 2.0 and r["argmax_vs_ram"] >= 251)
        results[arm] = r
        print(f"{arm}: dPPL={r['delta_ppl_pct']:+.3f}% argmax={r['argmax_vs_ram']}/256 pass={r['C7_pass']}", flush=True)
    out = {"experiment": "v1.1 selective quantization v2 (error-ranked hybrids) vs C7 thresholds",
           "dataset_sha256": file_sha, "arms": results,
           "note": "saved fractions: Konly80 ~0.45 (80% blocks at ~0.56 saving incl fp16-protected share), err20 ~0.60; see script for exact splice logic"}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (RESULTS / f"exp_f_selective2_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote benchmarks/results/exp_f_selective2_{ts}.json")


if __name__ == "__main__":
    main()
