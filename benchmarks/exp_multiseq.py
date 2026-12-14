"""Multi-request isolation experiment (V3 Phase C): two independent
sequences interleaved on ONE llama.cpp context (n_seq_max=2). Mid-flight:
seq0 snapshot->SSD->RECLAIM all its blocks while seq1 keeps generating;
seq1 tokens must match its solo baseline; then seq0 restored and its
tokens must match seq0 solo baseline. Proves per-seq ownership/isolation
of copy/reclaim/restore (stream-aware patch). Honest scope: interleaved
scheduling on one thread-pool decode path (no concurrent decode threads);
reclaim between decode steps only.
Reproducible: python3 benchmarks/exp_multiseq.py"""
from __future__ import annotations
import json, os, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_SSD, CODEC_RAW
from llamacpp_backend import LlamaCppBackend

MODEL = os.environ.get("MOSAIC_MODEL_135M", os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf"))
PA = "The history of the railway began in the early nineteenth century when steam locomotives first carried passengers between towns. "
PB = "In a small kitchen garden behind the cottage, tomatoes ripened slowly through the warm August afternoons while bees moved between the rows. "
TPB, PLEN, GEN = 16, 512, 24


def solo_tokens(model, ids):
    be = LlamaCppBackend(model, n_ctx=4096, threads=4, tokens_per_block=TPB, n_seq_max=1, kv_mmap=True)
    try:
        lg = be.prefill_seq(0, ids)
        out = []
        cur = np.array(lg)
        for _ in range(GEN):
            t = int(np.argmax(cur)); out.append(t)
            cur = np.array(be.step(t, be.position_of(0), seq=0))
        return out
    finally:
        be.close()


def main():
    be = LlamaCppBackend(MODEL, n_ctx=4096, threads=4, tokens_per_block=TPB, n_seq_max=2, kv_mmap=True)
    out = {"model": MODEL, "plen": PLEN, "gen": GEN}
    try:
        ids0 = be.tokenize(PA * 30)[:PLEN]
        ids1 = be.tokenize(PB * 30)[:PLEN]
        # solo baselines (separate backends, same model)
        base0 = solo_tokens(MODEL, ids0)
        base1 = solo_tokens(MODEL, ids1)
        # interleaved run
        lg0 = be.prefill_seq(0, ids0)
        lg1 = be.prefill_seq(1, ids1)
        tks = {0: [], 1: []}
        cur = {0: np.array(lg0), 1: np.array(lg1)}
        for r in range(8):  # interleave 8 rounds
            for s in (0, 1):
                t = int(np.argmax(cur[s])); tks[s].append(t)
                cur[s] = np.array(be.step(t, be.position_of(s), seq=s))
        # seq0: snapshot -> SSD -> reclaim ALL full blocks; seq1 continues
        pos0 = be.position_of(0)
        nb = pos0 // TPB
        h = _lib.mosaic_create(1 << 62, b"build/exp_ssd/multiseq", be.kv_dim, be.n_layers, TPB, 1, 0)
        assert h
        try:
            t0 = time.perf_counter()
            for l in range(be.n_layers):
                for b in range(nb):
                    K, V = be.get_kv_block(l, b, seq=0)
                    assert _lib.mosaic_put_block(h, 0, l, b, b * TPB, TPB, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                    _lib.mosaic_move_block(h, 0, l, b, TIER_SSD, CODEC_RAW)
            snap_s = time.perf_counter() - t0
            t0 = time.perf_counter()
            released = sum(max(be.reclaim_block(l, b, seq=0), 0) for l in range(be.n_layers) for b in range(nb))
            rec_s = time.perf_counter() - t0
            # seq1 generates 8 more while seq0 pages are unmapped
            for r in range(8):
                t = int(np.argmax(cur[1])); tks[1].append(t)
                cur[1] = np.array(be.step(t, be.position_of(1), seq=1))
            iso_mid = tks[1] == base1[:len(tks[1])]
            # restore seq0, continue both
            t0 = time.perf_counter()
            K = np.empty((TPB, be.kv_dim), dtype=np.float32); V = np.empty_like(K)
            for l in range(be.n_layers):
                for b in range(nb):
                    assert _lib.mosaic_get_block(h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                    be.set_kv_block(l, b, K, V, seq=0)
            rest_s = time.perf_counter() - t0
            for r in range(GEN):  # top up each seq to GEN total (seq0:16, seq1:8)
                for s in (0, 1):
                    if len(tks[s]) < GEN:
                        t = int(np.argmax(cur[s])); tks[s].append(t)
                        cur[s] = np.array(be.step(t, be.position_of(s), seq=s))
        finally:
            _lib.mosaic_destroy(h)
        out.update({
            "seq0_tokens_match": tks[0] == base0, "seq1_tokens_match": tks[1] == base1,
            "seq1_isolated_during_seq0_reclaim": iso_mid,
            "seq0_reclaimed_bytes": int(released), "snapshot_s": snap_s, "reclaim_s": rec_s, "restore_s": rest_s,
            "seq0_first_diverge": next((i for i, (a, b) in enumerate(zip(tks[0], base0)) if a != b), None),
            "seq1_first_diverge": next((i for i, (a, b) in enumerate(zip(tks[1], base1)) if a != b), None),
        })
        print(json.dumps(out, indent=1), flush=True)
    finally:
        be.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_multiseq_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
