"""MOSAIC + llama.cpp end-to-end demonstration (V2, REAL backend).

Flow per managed arm: llama.cpp prefill (256 tok) + greedy gen 8 ->
snapshot every KV block (llama_kv_copy_out) into libmosaic ->
demote (static_ssd: all->SSD RAW | adaptive: real controller
mosaic_enforce_budget under tight budget | int8: all->INT8 lossy) ->
simulate eviction by zeroing cache blocks via llama_kv_copy_in (llama
public API has no per-block evict; seq_rm would destroy positions, so
zeroing is the honest simulation, labelled) -> restore from libmosaic ->
continue greedy gen 16. Tokens compared to an unmanaged llama.cpp run.
Reproducible: python3 benchmarks/demo_llamacpp.py [--model PATH] [--arms ...]
"""
from __future__ import annotations
import argparse, json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_RAM, TIER_SSD, TIER_COMP, TIER_DROP, CODEC_RAW, CODEC_INT8
from llamacpp_backend import LlamaCppBackend

PROMPT = ("The history of the railway began in the early nineteenth century, when steam "
          "locomotives first carried passengers between industrial towns in northern England. ")
GEN1, GEN2, TPB = 8, 16, 8  # TPB=8: 256+8=264 divisible -> only full blocks snapshot/restored (honest scope)


def greedy(be: LlamaCppBackend, n: int, logits) -> tuple[list[int], object]:
    """Append n greedy tokens given logits predicting the first; feed each
    back. Returns (tokens, logits_after_last_feed) so callers can continue
    without double-feeding."""
    out = []
    for _ in range(n):
        tok = int(np.argmax(logits))
        out.append(tok)
        logits = np.array(be.step(tok, be.position))
    return out, logits


def decode_prompt_and_prime(be: LlamaCppBackend, ids: list[int]) -> np.ndarray:
    last = None
    for tok in ids:
        last = np.array(be.step(int(tok), be.position))
    return last  # logits predicting token after prompt


def unmanaged(model: str, ids: list[int]) -> dict:
    be = LlamaCppBackend(model, n_ctx=2048, threads=4, tokens_per_block=TPB)
    try:
        t0 = time.perf_counter()
        logits = decode_prompt_and_prime(be, ids)
        toks, _ = greedy(be, GEN1 + GEN2, logits)
        return {"tokens": toks, "wall_s": time.perf_counter() - t0,
                "kv_dim": be.kv_dim, "n_layers": be.n_layers}
    finally:
        be.close()


def managed(model: str, ids: list[int], arm: str, ref_tokens: list[int]) -> dict:
    be = LlamaCppBackend(model, n_ctx=2048, threads=4, tokens_per_block=TPB)
    kv_dim, n_layers = be.kv_dim, be.n_layers
    ssd_dir = f"build/exp_ssd/llama_demo_{arm}"
    req = (len(ids) + GEN1 + GEN2) * n_layers * kv_dim * 2 * 4
    h = _lib.mosaic_create(int(req * 0.35) if arm == "adaptive" else int(req * 2),
                           ssd_dir.encode(), kv_dim, n_layers, TPB, 1, 0)
    assert h, "mosaic_create failed"
    phases = {}
    try:
        t0 = time.perf_counter()
        logits = decode_prompt_and_prime(be, ids)
        toks, next_logits = greedy(be, GEN1, logits)
        phases["prefill_gen1_s"] = time.perf_counter() - t0
        pos = be.position
        nblocks = (pos + TPB - 1) // TPB
        tok_arr = (md.ctypes.c_int * len(ids))(*ids)
        _lib.mosaic_set_tokens(h, 0, tok_arr, len(ids))
        t0 = time.perf_counter()
        K = np.empty((TPB, kv_dim), dtype=np.float32); V = np.empty_like(K)
        for l in range(n_layers):
            for b in range(nblocks):
                Kb, Vb = be.get_kv_block(l, b)
                _lib.mosaic_put_block(h, 0, l, b, b * TPB, TPB, Kb.ctypes.data_as(_F32P), Vb.ctypes.data_as(_F32P))
        phases["snapshot_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        demoted = 0; tier_counts = {}
        if arm == "ssd":
            for l in range(n_layers):
                for b in range(nblocks):
                    _lib.mosaic_move_block(h, 0, l, b, TIER_SSD, CODEC_RAW)
        elif arm == "int8":
            for l in range(n_layers):
                for b in range(nblocks):
                    _lib.mosaic_move_block(h, 0, l, b, TIER_COMP, CODEC_INT8)
        elif arm == "adaptive":
            _lib.mosaic_set_ram_budget(h, int(req * 0.35))
            demoted = _lib.mosaic_enforce_budget(h)
        phases["demote_s"] = time.perf_counter() - t0
        phases["demoted_by_controller"] = int(demoted)
        # tier census + eviction simulation (zero every block in cache)
        t0 = time.perf_counter()
        Z = np.zeros((TPB, kv_dim), dtype=np.float32)
        for l in range(n_layers):
            for b in range(nblocks):
                be.set_kv_block(l, b, Z, Z)
                m = meta_of(h, 0, l, b)
                tier_counts[m] = tier_counts.get(m, 0) + 1
        phases["evict_zero_s"] = time.perf_counter() - t0
        phases["tier_counts_after_demote"] = {str(k): v for k, v in tier_counts.items()}
        t0 = time.perf_counter()
        for l in range(n_layers):
            for b in range(nblocks):
                ok = _lib.mosaic_get_block(h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                assert ok, f"get_block failed l={l} b={b}"
                be.set_kv_block(l, b, K, V)
        phases["restore_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        # cache restored to post-GEN1 state; next_logits still valid (no re-feed)
        rest, _ = greedy(be, GEN2, next_logits)
        cont = toks + rest
        phases["gen2_s"] = time.perf_counter() - t0
        div = next((i for i, (a, b2) in enumerate(zip(cont, ref_tokens)) if a != b2), None)
        st = json.loads(stats_of(h))
        return {"arm": arm, "tokens": cont, "n_match_ref": sum(a == b2 for a, b2 in zip(cont, ref_tokens)),
                "first_diverge_idx": div, "phases_s": phases, "stats": st}
    finally:
        _lib.mosaic_destroy(h)
        be.close()


def meta_of(h, seq, l, b):
    ts = tc = tier = codec = None
    rb = sb = md.ctypes.c_ulonglong(0)
    tsv, tcv, tiv, cov = (md.ctypes.c_int(0) for _ in range(4))
    ok = _lib.mosaic_get_meta(h, int(seq), int(l), int(b),
                              md.ctypes.byref(tsv), md.ctypes.byref(tcv),
                              md.ctypes.byref(tiv), md.ctypes.byref(cov),
                              md.ctypes.byref(rb), md.ctypes.byref(sb))
    return tiv.value if ok else -1


def stats_of(h) -> str:
    buf = md.ctypes.create_string_buffer(8192)
    _lib.mosaic_stats_json(h, buf, 8192)
    return buf.value.decode()



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/Users/apple/open-discovery/torchless/models/smollm2-135m-q8_0.gguf")
    ap.add_argument("--arms", default="ssd,adaptive,int8")
    a = ap.parse_args()
    be_tmp = LlamaCppBackend(a.model, n_ctx=2048, threads=4, tokens_per_block=TPB)
    try:
        ids = be_tmp.tokenize(PROMPT * 30)[:256]
        assert len(ids) == 256, len(ids)
        kv_dim = be_tmp.kv_dim
    finally:
        be_tmp.close()
    print(f"prompt tokens={len(ids)} kv_dim={kv_dim}", flush=True)
    ref = unmanaged(a.model, ids)
    print(f"unmanaged wall={ref['wall_s']:.1f}s tokens[:8]={ref['tokens'][:8]}", flush=True)
    out = {"model": a.model, "prompt_len": len(ids), "ref": ref, "arms": {}}
    for arm in a.arms.split(","):
        r = managed(a.model, ids, arm, ref["tokens"])
        out["arms"][arm] = r
        print(f"{arm}: match={r['n_match_ref']}/{len(ref['tokens'])} diverge={r['first_diverge_idx']} "
              f"phases={ {k: round(v,3) if isinstance(v,float) else v for k,v in r['phases_s'].items() if k!='tier_counts_after_demote'} }", flush=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/demo_llamacpp_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
