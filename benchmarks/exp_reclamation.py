"""DECISIVE runtime-reclamation experiment (V2.1): does MOSAIC actually
return llama.cpp KV-cache memory to the OS during live inference?

Arms (135M Q8_0, prompt 4096 tok, TPB=16, threads=4, greedy):
  A unmanaged            — baseline tokens + RSS (no MOSAIC ops)
  B demote-no-reclaim    — snapshot->SSD, restore; RSS must stay ~flat
  C demote+reclaim       — snapshot->SSD, munmap oldest 65% blocks,
                           restore, RSS must drop by ~reclaimed bytes
  D adaptive+reclaim     — real controller enforce (35% budget), reclaim
                           demoted blocks, restore, RSS/tokens recorded
RSS: mach TASK_VM_INFO resident_size + phys_footprint at phase boundaries
(plus ru_maxrss peak). KV bytes computed exactly from dims.
Tokens: exact match vs A required for PASS classification per arm.
Reproducible: python3 benchmarks/exp_reclamation.py [--prompt 4096] [--cycles 3]
Requires patched libllama with MOSAIC_KV_MMAP support (see patch file).
"""
from __future__ import annotations
import argparse, ctypes, json, os, pathlib, resource, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_SSD, TIER_COMP, CODEC_RAW, CODEC_ZLIB
from llamacpp_backend import LlamaCppBackend

MODEL = os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf")  # overridable via --model/env
PROMPT_TEXT = ("The history of the railway began in the early nineteenth century when steam "
               "locomotives first carried passengers between industrial towns. ")
TPB, GEN = 16, 32

_libsys = ctypes.CDLL("libSystem.dylib") if sys.platform == "darwin" else None


def mem_kb() -> dict:
    """Phase RSS: macOS mach TASK_VM_INFO; Linux /proc/self/status VmRSS/VmHWM
    (+page faults from getrusage on both)."""
    faults = resource.getrusage(resource.RUSAGE_SELF)
    base = {"peak_maxrss_kb": int(faults.ru_maxrss), "minflt": int(faults.ru_minflt), "majflt": int(faults.ru_majflt)}
    if sys.platform == "darwin":
        buf = ctypes.create_string_buffer(1024)
        count = ctypes.c_uint32(256)
        rc = _libsys.task_info(_libsys.mach_task_self(), 22, buf, ctypes.byref(count))  # TASK_VM_INFO
        w = ctypes.cast(buf, ctypes.POINTER(ctypes.c_uint64))
        base.update({"resident_kb": int(w[2] // 1024) if rc == 0 else -1,
                     "footprint_kb": int(w[18] // 1024) if rc == 0 else -1})
    else:
        st = {}
        for line in open("/proc/self/status"):
            if line.startswith(("VmRSS:", "VmHWM:")):
                k, v = line.split(":"); st[k] = int(v.split()[0])
        base.update({"resident_kb": st.get("VmRSS", -1), "footprint_kb": st.get("VmHWM", -1)})
    return base


def greedy_from(be, logits, n):
    toks, cur = [], np.array(logits)
    for _ in range(n):
        t = int(np.argmax(cur)); toks.append(t)
        cur = np.array(be.step(t, be.position))
    return toks, cur


def meta_tier(h, l, b):
    rb = sb = ctypes.c_ulonglong(0)
    tsv, tcv, tiv, cov = (ctypes.c_int(0) for _ in range(4))
    ok = _lib.mosaic_get_meta(h, 0, int(l), int(b), ctypes.byref(tsv), ctypes.byref(tcv),
                              ctypes.byref(tiv), ctypes.byref(cov), ctypes.byref(rb), ctypes.byref(sb))
    return tiv.value if ok else -1


def snapshot_all(be, h, nblocks, put_tier=True):
    for l in range(be.n_layers):
        for b in range(nblocks):
            K, V = be.get_kv_block(l, b)
            assert _lib.mosaic_put_block(h, 0, l, b, b * TPB, TPB, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))


def restore_range(be, h, layers_blocks):
    K = np.empty((TPB, be.kv_dim), dtype=np.float32); V = np.empty_like(K)
    for (l, b) in layers_blocks:
        ok = _lib.mosaic_get_block(h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
        if not ok:
            raise RuntimeError(f"restore failed l={l} b={b} (must abort loudly, never continue)")
        be.set_kv_block(l, b, K, V)


def run_arm(arm: str, ids: list[int], kv_bytes_per_tok: float, cycles: int, model: str = MODEL) -> dict:
    mmap = arm in ("C", "D")
    be = LlamaCppBackend(model, n_ctx=8192, threads=4, tokens_per_block=TPB, kv_mmap=mmap)
    n_layers, kv_dim = be.n_layers, be.kv_dim
    out = {"arm": arm, "kv_mmap": mmap, "mem": {}}
    try:
        out["n_layers"], out["kv_dim"] = n_layers, kv_dim
        t0 = time.perf_counter()
        logits = be.prefill_batch(ids)
        out["mem"]["after_prefill"] = mem_kb()
        out["prefill_s"] = time.perf_counter() - t0
        pos = be.position
        nblocks = pos // TPB
        all_blocks = [(l, b) for l in range(n_layers) for b in range(nblocks)]
        out["kv_total_mb"] = pos * kv_bytes_per_tok / 1e6  # kv_bytes_per_tok already includes layers+K/V
        toks_all, cur = greedy_from(be, logits, 8)
        ref_logits = cur
        if arm == "A":
            more, _ = greedy_from(be, cur, GEN - 8)
            out["tokens"] = toks_all + more
            out["mem"]["final"] = mem_kb()
            return out
        # MOSAIC setup
        req = pos * n_layers * kv_dim * 2 * 4
        h = _lib.mosaic_create(int(req * (0.35 if arm == "D" else 2.0)),
                               f"build/exp_ssd/reclaim_{arm}".encode(), kv_dim, n_layers, TPB, 1, 0)
        assert h
        try:
            tok_arr = (ctypes.c_int * len(ids))(*ids)
            _lib.mosaic_set_tokens(h, 0, tok_arr, len(ids))
            t0 = time.perf_counter(); snapshot_all(be, h, nblocks); out["snapshot_s"] = time.perf_counter() - t0
            out["mem"]["after_snapshot"] = mem_kb()
            for cyc in range(cycles):
                t0 = time.perf_counter()
                if arm == "B":
                    for (l, b) in all_blocks:
                        _lib.mosaic_move_block(h, 0, l, b, TIER_SSD, CODEC_RAW)
                    demoted = all_blocks
                elif arm == "C":
                    for (l, b) in all_blocks:
                        _lib.mosaic_move_block(h, 0, l, b, TIER_SSD, CODEC_RAW)
                    keep_from = int(nblocks * 0.35)
                    demoted = [(l, b) for (l, b) in all_blocks if b < keep_from]
                else:  # D adaptive: real controller decides
                    _lib.mosaic_set_ram_budget(h, int(req * 0.35))
                    _lib.mosaic_enforce_budget(h)
                    demoted = [(l, b) for (l, b) in all_blocks if meta_tier(h, l, b) != 0]
                out[f"demote_s_c{cyc}"] = time.perf_counter() - t0
                out[f"mem_after_demote_c{cyc}"] = mem_kb()
                if arm in ("C", "D"):
                    t0 = time.perf_counter()
                    released = 0; rec_rc = []
                    for (l, b) in demoted:
                        r = be.reclaim_block(l, b)
                        rec_rc.append(r)
                        released += max(r, 0)
                    out[f"reclaim_s_c{cyc}"] = time.perf_counter() - t0
                    out[f"reclaimed_bytes_c{cyc}"] = int(released)
                    out[f"reclaim_rc_min_c{cyc}"] = int(min(rec_rc)) if rec_rc else None
                    out[f"mem_after_reclaim_c{cyc}"] = mem_kb()
                t0 = time.perf_counter()
                restore_range(be, h, demoted if arm in ("C", "D") else all_blocks)
                out[f"restore_s_c{cyc}"] = time.perf_counter() - t0
                out[f"mem_after_restore_c{cyc}"] = mem_kb()
                more, cur = greedy_from(be, cur, 4)
                toks_all += more
            more, _ = greedy_from(be, cur, GEN - len(toks_all))
            out["tokens"] = toks_all + more
            out["mem"]["final"] = mem_kb()
            st = ctypes.create_string_buffer(8192); _lib.mosaic_stats_json(h, st, 8192)
            out["stats"] = json.loads(st.value.decode())
            return out
        finally:
            _lib.mosaic_destroy(h)
    finally:
        be.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", type=int, default=4096)
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--arms", default="A,B,C,D")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--raw-ids", action="store_true", help="feed seeded random ids (tiny/random GGUF without tokenizer semantics)")
    a = ap.parse_args()
    be0 = LlamaCppBackend(a.model, n_ctx=8192, threads=4, tokens_per_block=TPB, kv_mmap=False)
    try:
        if a.raw_ids:
            ids = np.random.default_rng(7).integers(3, 4096, size=a.prompt).tolist()
        else:
            ids = be0.tokenize(PROMPT_TEXT * 400)[: a.prompt]
        kv_per_tok = be0.n_layers * be0.kv_dim * 2 * 4
    finally:
        be0.close()
    assert len(ids) == a.prompt, len(ids)
    out = {"model": a.model, "raw_ids": a.raw_ids, "platform": sys.platform, "prompt_len": len(ids), "tpb": TPB, "kv_bytes_per_tok": kv_per_tok,
           "method": "mach TASK_VM_INFO resident_size+phys_footprint at phase boundaries; ru_maxrss peak; greedy threads=4",
           "arms": {}}
    ref = None
    for arm in a.arms.split(","):
        r = run_arm(arm, ids, kv_per_tok, a.cycles, model=a.model)
        if arm == "A":
            ref = r["tokens"]
        if ref is not None and "tokens" in r:
            r["tokens_match_A"] = r["tokens"] == ref
            r["first_diverge"] = next((i for i, (x, y) in enumerate(zip(r["tokens"], ref)) if x != y), None)
        out["arms"][arm] = r
        print(f"arm {arm}: match={r.get('tokens_match_A')} prefill={r['prefill_s']:.1f}s "
              f"mem_after_prefill_res={r['mem']['after_prefill']['resident_kb']}KB "
              f"reclaimed_c0={r.get('reclaimed_bytes_c0')} mem_after_reclaim_c0={r.get('mem_after_reclaim_c0', {}).get('resident_kb')}", flush=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_reclamation_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
