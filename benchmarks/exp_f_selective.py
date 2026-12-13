"""Quality-aware selective quantization (v1.1 investigation, NOT a C7 pass claim).
Same held-out span/method as exp_f_ppl (section 4.3): teacher-forced scoring
of Gutenberg #1342 tokens 1792..2047 after round-tripping prefixes under
selective schemes. Arms: ram, int8_full, int8_Konly, int8_Vonly, int8_halfblocks.
Selective hybrids are built from the REAL codec: demote to INT8, read back
dequantized K/V, splice with original-precision counterparts into the window.
Reports dPPL, argmax-vs-RAM, theoretical+measured memory saving, round-trip time.
"""
from __future__ import annotations
import json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from exp_f_ppl import load_eval_ids, logprob
from mosaic_driver import Session, MODEL_135M, _lib, _F32P, TIER_COMP, CODEC_INT8

RESULTS = pathlib.Path("benchmarks/results")
ARMS = ["ram", "int8_full", "int8_Konly", "int8_Vonly", "int8_halfblocks"]


def run_arm(ids, arm):
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir=f"build/exp_ssd/pplsel_{arm}")
    try:
        s.new_sequence(0, ids[:1792])
        s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        s.seqs[0]["len"] = 1792
        s.active = 0
        rt = 0.0
        saved_frac = 0.0
        if arm != "ram":
            s.snapshot_active()
            t0 = time.perf_counter()
            # all complete blocks (1792/16=112 per layer)
            blocks = [(l, b) for l in range(s.n_layers) for b in range(112)]
            # originals
            orig = {}
            K = np.empty((16, s.kv_dim), dtype=np.float32); V = np.empty_like(K)
            for (l, b) in blocks:
                assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                orig[(l, b)] = (K.copy(), V.copy())
            # demote all to INT8, read dequantized
            deq = {}
            ram_after = 0
            for (l, b) in blocks:
                assert _lib.mosaic_move_block(s.h, 0, l, b, TIER_COMP, CODEC_INT8)
            for (l, b) in blocks:
                assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                deq[(l, b)] = (K.copy(), V.copy())
            m = s._meta(0, 0, 0)
            blob_bytes = m["ram_bytes"] if m else 0
            raw_bytes = 2 * 16 * s.kv_dim * 4
            # splice hybrids into window
            for (l, b) in blocks:
                K0, V0 = orig[(l, b)]; Kd, Vd = deq[(l, b)]
                if arm == "int8_full":
                    Kh, Vh = Kd, Vd
                elif arm == "int8_Konly":
                    Kh, Vh = Kd, V0
                elif arm == "int8_Vonly":
                    Kh, Vh = K0, Vd
                elif arm == "int8_halfblocks":
                    Kh, Vh = (Kd, Vd) if b % 2 == 0 else (K0, V0)
                else:
                    raise ValueError(arm)
                s.fwd.kcache_array(l, s.cap, s.kv_dim)[b * 16:(b + 1) * 16] = Kh
                s.fwd.vcache_array(l, s.cap, s.kv_dim)[b * 16:(b + 1) * 16] = Vh
            rt = time.perf_counter() - t0
            # measured saving fraction vs fp32 for the affected payload share
            per_block_saved = 1.0 - blob_bytes / raw_bytes
            saved_frac = per_block_saved * {"int8_full": 1.0, "int8_Konly": 0.5,
                                            "int8_Vonly": 0.5, "int8_halfblocks": 0.5}[arm]
        nll = 0.0; preds = []
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            preds.append(int(np.argmax(logits)))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i)
                logits = s.fwd.logits().copy()
        return {"mean_nll": nll / 256.0, "ppl": float(np.exp(nll / 256.0)), "preds": preds,
                "roundtrip_s": rt, "saved_frac_accounted": saved_frac}
    finally:
        s.close()


def main():
    ids, file_sha, total = load_eval_ids()
    results = {}
    ram_preds = None
    for arm in ARMS:
        r = run_arm(ids, arm)
        if arm == "ram":
            ram_preds = r["preds"]
        agree = sum(1 for a, b in zip(r["preds"], ram_preds) if a == b) if ram_preds else 256
        results[arm] = {"ppl": r["ppl"], "argmax_vs_ram": agree, "span": 256,
                        "roundtrip_s": r["roundtrip_s"], "saved_frac_accounted": r["saved_frac_accounted"]}
        print(f"{arm:16s} PPL={r['ppl']:.4f} argmax_vs_RAM={agree}/256 saved={r['saved_frac_accounted']:.3f} rt={r['roundtrip_s']:.2f}s", flush=True)
    ram_ppl = results["ram"]["ppl"]
    for a in results:
        results[a]["delta_ppl_pct"] = (results[a]["ppl"] / ram_ppl - 1.0) * 100.0
    out = {"experiment": "v1.1 selective quantization vs C7 thresholds (NOT a C7 pass claim unless argmax>=98% AND dPPL<=+2%)",
           "dataset_sha256": file_sha, "arms": results,
           "C7_thresholds": {"delta_ppl_max_pct": 2.0, "argmax_min_vs_ram": 251},
           "verdicts": {a: bool(results[a]["delta_ppl_pct"] <= 2.0 and results[a]["argmax_vs_ram"] >= 251) for a in ARMS}}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (RESULTS / f"exp_f_selective_{ts}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["verdicts"], indent=1))
    print(f"wrote benchmarks/results/exp_f_selective_{ts}.json")


if __name__ == "__main__":
    main()
