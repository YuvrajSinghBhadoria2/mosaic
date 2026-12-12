"""Experiment G: retrieval-vs-recompute crossover + codec costs on REAL KV.

Captures a real KV prefix (prompt decode on 135M), then measures, per prefix
length L in {64,128,256,512,1024}:
- replay (recompute) time: scratch-ctx token-by-token prefix replay (fresh reset)
- SSD restore time: snapshot blocks → demote SSD(raw) → get_block (warm cache;
  F_NOCACHE variant if enabled via --nocache in Session is NOT used here —
  labelled warm-cache SSD)
- decompress restore time after FP16 / INT8 / ZLIB demotion
- codec ratios on the captured bytes
Outputs CSV + JSON with measured crossover (or its absence). Do NOT run
concurrently with other benchmarks (CPU contention).

Usage: python3 benchmarks/exp_crossover.py [--iters 3]
"""
from __future__ import annotations
import argparse, csv, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import (Session, tokenize, MODEL_135M, _lib, _F32P,
                           TIER_COMP, TIER_SSD, CODEC_RAW, CODEC_ZLIB,
                           CODEC_FP16, CODEC_INT8)

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
PARA = ("The history of the railway began in the early nineteenth century "
        "when steam locomotives first carried passengers between industrial towns. ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=3)
    ap.add_argument("--max-len", type=int, default=1024)
    args = ap.parse_args()
    ids = tokenize(MODEL_135M, PARA * 16)
    ids = ids[: args.max_len]
    print(f"capturing KV for {len(ids)} prompt tokens...")
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir="build/exp_ssd/crossover")
    rows = []
    try:
        s.new_sequence(0, ids)
        s.prefill(0)
        s.snapshot_active()
        seq_len = len(ids)
        nblocks = (seq_len + 15) // 16
        total_bytes = seq_len * 30 * 192 * 2 * 4
        print(f"captured {total_bytes/1e6:.2f} MB fp32 KV, blocks/layer={nblocks}")
        for L in (64, 128, 256, 512, 1024):
            if L > seq_len:
                continue
            nb = (L + 15) // 16
            nbytes = L * 30 * 192 * 2 * 4
            # --- replay time (fresh scratch reset each iter) ---
            replay_ts = []
            for _ in range(args.iters):
                s._scratch_state = {"seq": None, "len": 0, "K": None, "V": None}
                t0 = time.perf_counter()
                s._replay_prefix(0, L)
                replay_ts.append(time.perf_counter() - t0)
            # --- SSD restore: demote blocks covering [0,L) then get them ---
            def timed_restore(tier, codec):
                samples = []
                for _ in range(args.iters):
                    # re-snapshot to RAM state first (from current placement)
                    s.snapshot_active()
                    t0 = time.perf_counter()
                    for l in range(30):
                        for b in range(nb):
                            _lib.mosaic_move_block(s.h, 0, l, b, tier, codec)
                    t_place = time.perf_counter() - t0
                    K = np.empty((16, s.kv_dim), dtype=np.float32)
                    V = np.empty_like(K)
                    t0 = time.perf_counter()
                    for l in range(30):
                        for b in range(nb):
                            ok = _lib.mosaic_get_block(s.h, 0, l, b,
                                                       K.ctypes.data_as(_F32P),
                                                       V.ctypes.data_as(_F32P))
                            assert ok, f"restore failed L={L} tier={tier}"
                    samples.append((t_place, time.perf_counter() - t0))
                return samples
            ssd = timed_restore(TIER_SSD, CODEC_RAW)
            fp16 = timed_restore(TIER_COMP, CODEC_FP16)
            int8 = timed_restore(TIER_COMP, CODEC_INT8)
            zlib = timed_restore(TIER_COMP, CODEC_ZLIB)
            st = s.stats()
            row = {
                "prefix_len": L, "bytes_fp32": nbytes,
                "replay_s_median": statistics.median(replay_ts),
                "replay_s_per_token": statistics.median(replay_ts) / L,
                "ssd_place_s_median": statistics.median(x[0] for x in ssd),
                "ssd_restore_s_median": statistics.median(x[1] for x in ssd),
                "ssd_restore_gbps": nbytes / statistics.median(x[1] for x in ssd) / 1e9,
                "fp16_restore_s_median": statistics.median(x[1] for x in fp16),
                "int8_restore_s_median": statistics.median(x[1] for x in int8),
                "zlib_restore_s_median": statistics.median(x[1] for x in zlib),
                "replay_vs_ssd_ratio": statistics.median(replay_ts) / statistics.median(x[1] for x in ssd),
            }
            rows.append(row)
            print(json.dumps(row, indent=1))
        s.snapshot_active()
        st = s.stats()
        print(f"final stats: {json.dumps(st)}")
    finally:
        s.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"crossover_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    summary = {"rows": rows,
               "verdict": "crossover exists" if any(r["replay_vs_ssd_ratio"] < 1.0 for r in rows)
                          else "NO crossover in measured range: replay slower than SSD restore at all L"}
    (RESULTS / f"crossover_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {csv_path}; verdict: {summary['verdict']}")


if __name__ == "__main__":
    main()
