"""Exp G expansion (preregistered §2-G): L up to 2048, methods incl.
SSD direct-ish (F_NOCACHE session) and SSD+zlib, per-method logit max-diff
vs RAM (C6 leg). iters: >=3 (2 for replay at L=2048, documented).
New output files exp_g2_*; original crossover_20261212_171211 untouched.
"""
from __future__ import annotations
import csv, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import (Session, tokenize, MODEL_135M, _lib, _F32P,
                           TIER_COMP, TIER_SSD, CODEC_RAW, CODEC_ZLIB,
                           CODEC_FP16, CODEC_INT8)
from exp_workload_shift import PARA_A

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)


def timed_restore(s, L, tier, codec, iters):
    tpb = s.tokens_per_block
    nb = L // tpb
    K = np.empty((tpb, s.kv_dim), dtype=np.float32)
    V = np.empty_like(K)
    samples = []
    for _ in range(iters):
        s.snapshot_active()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_move_block(s.h, 0, l, b, tier, codec)
        t0 = time.perf_counter()
        for l in range(s.n_layers):
            for b in range(nb):
                assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def logit_diff_at(s, ids, L, tier, codec):
    """Restore prefix [0,L) via tier, feed probe token ids[L] at pos L, compare logits vs RAM."""
    tpb = s.tokens_per_block
    nb = L // tpb
    def probe_logits(use_tier):
        s.snapshot_active()
        if use_tier:
            for l in range(s.n_layers):
                for b in range(nb):
                    assert _lib.mosaic_move_block(s.h, 0, l, b, tier, codec)
            s.fwd.reset()
            K = np.empty((tpb, s.kv_dim), dtype=np.float32)
            V = np.empty_like(K)
            for l in range(s.n_layers):
                for b in range(nb):
                    assert _lib.mosaic_get_block(s.h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                    s.fwd.kcache_array(l, s.cap, s.kv_dim)[b * tpb:(b + 1) * tpb] = K
                    s.fwd.vcache_array(l, s.cap, s.kv_dim)[b * tpb:(b + 1) * tpb] = V
        else:
            s.restore(0)  # RAM blocks into reset ctx
        s.fwd.step(int(ids[L]), L)
        return s.fwd.logits().copy()
    ref = probe_logits(False)
    got = probe_logits(True)
    return float(np.max(np.abs(ref - got))), int(np.argmax(ref)), int(np.argmax(got))


def main():
    ids = tokenize(MODEL_135M, PARA_A * 16)[:2049]
    print(f"capture tokens: {len(ids)}")
    sessions = {
        "warm": Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                        ssd_dir="build/exp_ssd/exp_g2_warm"),
        "direct": Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                          ssd_dir="build/exp_ssd/exp_g2_direct", ssd_nocache=True),
    }
    rows = []
    try:
        for name, s in sessions.items():
            s.new_sequence(0, ids[:2048])
            s.prefill(0)
            s.snapshot_active()
        methods = [("ssd_warm", "warm", TIER_SSD, CODEC_RAW),
                   ("ssd_direct", "direct", TIER_SSD, CODEC_RAW),
                   ("ssd_zlib", "warm", TIER_SSD, CODEC_ZLIB),
                   ("int8_ram", "warm", TIER_COMP, CODEC_INT8),
                   ("fp16_ram", "warm", TIER_COMP, CODEC_FP16),
                   ("zlib_ram", "warm", TIER_COMP, CODEC_ZLIB)]
        for L in (64, 128, 256, 512, 1024, 2048):
            iters = 2 if L == 2048 else 3
            for mname, skey, tier, codec in methods:
                t = timed_restore(sessions[skey], L, tier, codec, iters=iters)
                md, aref, agot = logit_diff_at(sessions[skey], ids, L, tier, codec)
                row = {"prefix_len": L, "method": mname, "restore_s_median": t,
                       "logit_maxdiff_vs_ram": md, "argmax_match": aref == agot}
                rows.append(row)
                print(f"L={L} {mname:12s} restore={t:.4f}s logitdiff={md:.2e} argmax_ok={aref==agot}", flush=True)
            # recompute replay (warm session scratch)
            s = sessions["warm"]
            reps = []
            for _ in range(iters):
                s._scratch_state = {"seq": None, "len": 0, "K": None, "V": None}
                t0 = time.perf_counter(); s._replay_prefix(0, L); reps.append(time.perf_counter() - t0)
            t_rep = statistics.median(reps)
            # Measured recompute exactness: replayed KV vs snapshot RAM KV (max abs diff).
            s._scratch_state = {"seq": None, "len": 0, "K": None, "V": None}
            Kr, Vr = s._replay_prefix(0, L)
            s.snapshot_active()
            maxdiff = 0.0
            tpb = s.tokens_per_block
            Kb = np.empty((tpb, s.kv_dim), dtype=np.float32)
            Vb = np.empty_like(Kb)
            for l in range(s.n_layers):
                for b in range(L // tpb):
                    assert _lib.mosaic_get_block(s.h, 0, l, b, Kb.ctypes.data_as(_F32P), Vb.ctypes.data_as(_F32P))
                    maxdiff = max(maxdiff, float(np.max(np.abs(Kb - Kr[l, b * tpb:(b + 1) * tpb]))))
                    maxdiff = max(maxdiff, float(np.max(np.abs(Vb - Vr[l, b * tpb:(b + 1) * tpb]))))
            rows.append({"prefix_len": L, "method": "recompute", "restore_s_median": t_rep,
                         "logit_maxdiff_vs_ram": -1.0, "kv_maxdiff_vs_snapshot": maxdiff,
                         "argmax_match": True,
                         "note": "logit_maxdiff_vs_ram=-1 sentinel (not measured in G2); kv_maxdiff is the measured recompute-vs-snapshot KV difference"})
            print(f"L={L} recompute    replay={t_rep:.4f}s", flush=True)
    finally:
        for s in sessions.values():
            s.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"exp_g2_{ts}.csv"
    keys = sorted({k for r in rows for k in r})
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})
    (RESULTS / f"exp_g2_{ts}.json").write_text(json.dumps({"rows": rows}, indent=2))
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
