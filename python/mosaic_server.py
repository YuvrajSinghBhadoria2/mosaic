"""MOSAIC HTTP server over patched libllama (Option B vertical slice).

Real HTTP requests reach llama.cpp (patched libllama via LlamaCppBackend);
MOSAIC's lossless block manager observes/manages KV per request:
prompt prefill + short gen -> snapshot blocks (llama_kv_copy_out) into
libmosaic -> demote (adaptive budget enforcement / static SSD) -> evict real
pages (llama_kv_reclaim/munmap, zeroing fallback) -> restore (copy_in) ->
continue generation. Token-exact vs unmanaged baseline is asserted by tests.

Concurrency (honest scope): each session owns ONE backend instance (one
llama_context, n_seq_max=1) checked out from a pool; requests on different
sessions decode genuinely in parallel on separate threads/contexts (ctypes
releases the GIL during llama_decode). One backend is never shared between
concurrent requests. This is a custom HTTP front-end over libllama, NOT the
upstream llama-server binary (Option A); responses label eviction honestly.

Usage: python3 python/mosaic_server.py --model <gguf> --port 18080 --pool 2
Env: MOSAIC_MODEL, MOSAIC_LLAMA_LIB (backend defaults apply).
"""
from __future__ import annotations
import argparse, ctypes, json, os, queue, resource, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vendor" / "torchless"))
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_SSD, CODEC_RAW
from llamacpp_backend import LlamaCppBackend

TPB = 8          # tokens per KV block (matches demo: full blocks only)
N_CTX = 2048
GEN1 = 8         # tokens generated before the offload/restore point (managed arms)


def _greedy(be: LlamaCppBackend, n: int, logits):
    out = []
    for _ in range(n):
        tok = int(np.argmax(logits))
        out.append(tok)
        logits = np.array(be.step(tok, be.position))
    return out, logits


def _prime(be: LlamaCppBackend, ids):
    # Batched prefill: one llama_decode call (GIL released throughout), so
    # concurrent sessions genuinely overlap on CPU instead of serializing
    # behind per-token Python stepping.
    return np.array(be.prefill_batch(list(ids)))


def _reset_backend(be: LlamaCppBackend) -> None:
    """Clear seq 0 cells so a pooled backend starts each request clean.
    NOTE: llama_memory_seq_rm takes the MEMORY object (llama_get_memory(ctx)),
    not the context — passing ctx segfaults (found by test)."""
    L = be._lib
    L.llama_get_memory.argtypes = [ctypes.c_void_p]
    L.llama_get_memory.restype = ctypes.c_void_p
    L.llama_memory_seq_rm.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    L.llama_memory_seq_rm.restype = ctypes.c_bool
    mem = L.llama_get_memory(ctypes.c_void_p(be._ctx))
    L.llama_memory_seq_rm(mem, 0, 0, -1)
    be._pos_per_seq.clear()
    be._pos = 0


def _meta_tier(h, seq, l, b):
    tsv, tcv, tiv, cov = (ctypes.c_int(0) for _ in range(4))
    rb = sb = ctypes.c_ulonglong(0)
    ok = _lib.mosaic_get_meta(h, int(seq), int(l), int(b), ctypes.byref(tsv), ctypes.byref(tcv),
                              ctypes.byref(tiv), ctypes.byref(cov), ctypes.byref(rb), ctypes.byref(sb))
    return tiv.value if ok else -1


def _stats(h):
    buf = ctypes.create_string_buffer(8192)
    _lib.mosaic_stats_json(h, buf, 8192)
    try:
        return json.loads(buf.value.decode())
    except Exception:
        return {}


def run_managed(be: LlamaCppBackend, ids, arm: str, budget_frac: float, max_tokens: int, req_id: str):
    """One managed request on an exclusively-checked-out backend.
    Returns (tokens, info). Caller owns backend checkout/reset/close."""
    kv_dim, n_layers = be.kv_dim, be.n_layers
    gen1 = min(GEN1, max_tokens)
    gen2 = max_tokens - gen1
    ssd_dir = f"build/exp_ssd/server_{req_id}"
    req_bytes = (len(ids) + max_tokens) * n_layers * kv_dim * 2 * 4
    budget = int(req_bytes * budget_frac) if arm == "adaptive" else int(req_bytes * 2)
    h = _lib.mosaic_create(budget, ssd_dir.encode(), kv_dim, n_layers, TPB, 1, 0)
    assert h, "mosaic_create failed"
    phases, eviction = {}, "none"
    try:
        t0 = time.perf_counter()
        logits = _prime(be, ids)
        toks, next_logits = _greedy(be, gen1, logits)
        phases["prefill_gen1_s"] = time.perf_counter() - t0
        pos = be.position
        nblocks = pos // TPB  # full blocks only (honest scope)
        tok_arr = (ctypes.c_int * len(ids))(*ids)
        _lib.mosaic_set_tokens(h, 0, tok_arr, len(ids))
        t0 = time.perf_counter()
        K = np.empty((TPB, kv_dim), dtype=np.float32); V = np.empty_like(K)
        for l in range(n_layers):
            for b in range(nblocks):
                Kb, Vb = be.get_kv_block(l, b)
                _lib.mosaic_put_block(h, 0, l, b, b * TPB, TPB, Kb.ctypes.data_as(_F32P), Vb.ctypes.data_as(_F32P))
        phases["snapshot_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        demoted = 0
        if arm == "ssd":
            for l in range(n_layers):
                for b in range(nblocks):
                    _lib.mosaic_move_block(h, 0, l, b, TIER_SSD, CODEC_RAW)
            demoted = n_layers * nblocks
        elif arm == "adaptive":
            _lib.mosaic_set_ram_budget(h, int(req_bytes * budget_frac))
            demoted = _lib.mosaic_enforce_budget(h)
        phases["demote_s"] = time.perf_counter() - t0
        # Evict: real page reclaim (munmap) per demoted block; zeroing fallback.
        t0 = time.perf_counter()
        Z = np.zeros((TPB, kv_dim), dtype=np.float32)
        tier_counts, reclaimed_bytes = {}, 0
        for l in range(n_layers):
            for b in range(nblocks):
                tier = _meta_tier(h, 0, l, b)
                tier_counts[tier] = tier_counts.get(tier, 0) + 1
                if tier != 0:  # not RAM-resident -> evict from llama cache
                    rb = be.reclaim_block(l, b)
                    if rb >= 0:
                        reclaimed_bytes += rb; eviction = "reclaim"
                    else:
                        be.set_kv_block(l, b, Z, Z); eviction = "zeroing"
        phases["evict_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        for l in range(n_layers):
            for b in range(nblocks):
                ok = _lib.mosaic_get_block(h, 0, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                assert ok, f"get_block failed l={l} b={b}"
                be.set_kv_block(l, b, K, V)
        phases["restore_s"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        rest, _ = _greedy(be, gen2, next_logits)
        phases["gen2_s"] = time.perf_counter() - t0
        st = _stats(h)
        info = {"arm": arm, "phases_s": {k: round(v, 4) for k, v in phases.items()},
                "demoted": int(demoted), "eviction": eviction,
                "reclaimed_bytes": int(reclaimed_bytes),
                "tier_counts_after_demote": {str(k): v for k, v in tier_counts.items()},
                "ssd_bytes_written": int(st.get("ssd_bytes_written", 0)),
                "ssd_bytes_read": int(st.get("ssd_bytes_read", 0)),
                "blocks_snapshot": int(nblocks * n_layers)}
        return toks + rest, info
    finally:
        _lib.mosaic_destroy(h)


def run_unmanaged(be: LlamaCppBackend, ids, max_tokens: int):
    logits = _prime(be, ids)
    toks, _ = _greedy(be, max_tokens, logits)
    return toks, {"arm": "unmanaged"}


class ServerState:
    def __init__(self, model, pool_size, n_threads):
        self.model, self.pool_size = model, pool_size
        self._pool: queue.Queue = queue.Queue()
        self._all = []
        for _ in range(pool_size):
            be = LlamaCppBackend(model, n_ctx=N_CTX, threads=n_threads, tokens_per_block=TPB, kv_mmap=True)
            self._all.append(be); self._pool.put(be)
        self._lock = threading.Lock()
        self._serving = None

    def checkout(self):
        return self._pool.get(timeout=120)

    def checkin(self, be):
        _reset_backend(be)
        self._pool.put(be)

    def close_all(self):
        for be in self._all:
            try:
                be.close()
            except Exception:
                pass
        self._all.clear()


def make_handler(state: ServerState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):  # quiet
            pass

        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"status": "ok", "pool_size": state.pool_size,
                                 "model": state.model, "tpb": TPB, "n_ctx": N_CTX})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            t_start = time.perf_counter()
            try:
                n = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(n) or b"{}")
            except Exception as e:
                return self._send(400, {"error": f"bad json: {e}"})
            if self.path == "/shutdown":
                self._send(200, {"status": "shutting down"})
                threading.Thread(target=state._serving.shutdown, daemon=True).start()
                return
            if self.path != "/completion":
                return self._send(404, {"error": "not found"})
            prompt = req.get("prompt", "")
            max_tokens = int(req.get("max_tokens", 24))
            arm = req.get("arm", "adaptive")
            budget_frac = float(req.get("budget_frac", 0.35))
            if arm not in ("adaptive", "ssd", "unmanaged"):
                return self._send(400, {"error": f"unknown arm {arm!r}"})
            be = state.checkout()
            req_id = uuid.uuid4().hex[:12]
            rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            try:
                ids = be.tokenize(prompt)
                if len(ids) + max_tokens > N_CTX - 16:
                    return self._send(400, {"error": "prompt+max_tokens exceeds n_ctx"})
                if arm == "unmanaged":
                    toks, info = run_unmanaged(be, ids, max_tokens)
                else:
                    toks, info = run_managed(be, ids, arm, budget_frac, max_tokens, req_id)
                lat = time.perf_counter() - t_start
                info.update({"tokens": toks, "n_prompt_tokens": len(ids),
                             "latency_s": round(lat, 4),
                             "throughput_tok_s": round(len(toks) / lat, 2) if lat > 0 else 0,
                             "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1),
                             "concurrency_model": "one backend instance per session; parallel decode across sessions"})
                self._send(200, info)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            finally:
                state.checkin(be)
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf"))
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--pool", type=int, default=2)
    ap.add_argument("--threads", type=int, default=2, help="llama threads per session context")
    a = ap.parse_args()
    Path("build/exp_ssd").mkdir(parents=True, exist_ok=True)
    state = ServerState(a.model, a.pool, a.threads)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(state))
    state._serving = srv
    print(f"mosaic_server on 127.0.0.1:{a.port} pool={a.pool} model={a.model}", flush=True)
    try:
        srv.serve_forever()
    finally:
        state.close_all()
        print("mosaic_server closed all backends cleanly", flush=True)


if __name__ == "__main__":
    main()
