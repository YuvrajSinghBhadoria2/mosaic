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


def _truncate_backend(be: LlamaCppBackend, boundary: int) -> None:
    """Remove seq-0 KV cells at positions >= boundary so the next decode
    batch starting at `boundary` is consecutive (Y = X+1 in llama terms).
    Cells < boundary are kept (prefix KV reuse)."""
    L = be._lib
    L.llama_get_memory.argtypes = [ctypes.c_void_p]
    L.llama_get_memory.restype = ctypes.c_void_p
    L.llama_memory_seq_rm.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    L.llama_memory_seq_rm.restype = ctypes.c_bool
    mem = L.llama_get_memory(ctypes.c_void_p(be._ctx))
    L.llama_memory_seq_rm(mem, 0, int(boundary), -1)
    be._pos_per_seq[0] = int(boundary)
    be._pos = int(boundary)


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


def run_managed(be: LlamaCppBackend, ids, arm: str, budget_frac: float, max_tokens: int, req_id: str, budget_bytes_abs=None):
    """One managed request on an exclusively-checked-out backend.
    Returns (tokens, info). Caller owns backend checkout/reset/close."""
    kv_dim, n_layers = be.kv_dim, be.n_layers
    gen1 = min(GEN1, max_tokens)
    gen2 = max_tokens - gen1
    ssd_dir = f"build/exp_ssd/server_{req_id}"
    req_bytes = (len(ids) + max_tokens) * n_layers * kv_dim * 2 * 4
    budget = int(req_bytes * budget_frac) if arm == "adaptive" else int(req_bytes * 2)
    if arm == "adaptive" and budget_bytes_abs is not None:
        budget = min(budget, int(budget_bytes_abs))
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
            _lib.mosaic_set_ram_budget(h, budget)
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
        info = {"arm": arm, "budget_bytes": int(budget), "phases_s": {k: round(v, 4) for k, v in phases.items()},
                "demoted": int(demoted), "eviction": eviction,
                "reclaimed_bytes": int(reclaimed_bytes),
                "tier_counts_after_demote": {str(k): v for k, v in tier_counts.items()},
                "ssd_bytes_written": int(st.get("ssd_bytes_written", 0)),
                "ssd_bytes_read": int(st.get("ssd_bytes_read", 0)),
                "blocks_snapshot": int(nblocks * n_layers)}
        return toks + rest, info
    finally:
        _lib.mosaic_destroy(h)


def run_managed_reuse(be: LlamaCppBackend, ids, arm: str, budget_frac: float, max_tokens: int, req_id: str, entry, budget_bytes_abs=None):
    """Sticky adaptive turn with block-aligned KV reuse.

    entry: {"handle":h, "ids":[...], "boundary":int} from the previous turn of
    this session, or None. The pinned backend still holds prefix KV
    in-context: truncate cells >= boundary, prime only ids[boundary:],
    snapshot ALL blocks from llama (prefix included: llama rewrites some
    prefix V rows during continuation prime, so restoring stale stored
    prefix values would diverge), then demote/evict/restore as usual.
    Returns (tokens, info, handle, new_boundary). A fresh handle is created
    each turn (BlockManager put_block is sealed: existing block ids are
    immutable, so re-snapshotting into the old handle would silently keep
    stale blocks); the old handle is destroyed on success. Caller owns the
    returned handle lifecycle (destroyed on session close/expiry)."""
    kv_dim, n_layers = be.kv_dim, be.n_layers
    gen1 = min(GEN1, max_tokens)
    gen2 = max_tokens - gen1
    boundary = 0
    old_h = entry.get("handle") if entry else None
    if entry and old_h:
        pref = 0
        for a, b in zip(entry["ids"], ids):
            if a != b:
                break
            pref += 1
        # snap_boundary = blocks actually stored in the MOSAIC handle (may lag
        # the in-context boundary after unmanaged turns); fall back to boundary.
        snap = entry.get("snap_boundary", entry.get("boundary", 0))
        boundary = min(snap, (pref // TPB) * TPB, ((len(ids) - 1) // TPB) * TPB)
        if boundary < TPB:
            boundary = 0
    # Fresh handle every turn (see docstring: sealed put_block).
    ssd_dir = f"build/exp_ssd/server_{req_id}"
    req_bytes0 = (len(ids) + max_tokens) * n_layers * kv_dim * 2 * 4
    b0 = int(req_bytes0 * budget_frac)
    if budget_bytes_abs is not None:
        b0 = min(b0, int(budget_bytes_abs))
    h = _lib.mosaic_create(b0, ssd_dir.encode(), kv_dim, n_layers, TPB, 1, 0)
    assert h, "mosaic_create failed"
    if not old_h:
        boundary = 0
    req_bytes = (len(ids) + max_tokens) * n_layers * kv_dim * 2 * 4
    budget = int(req_bytes * budget_frac)
    if budget_bytes_abs is not None:
        budget = min(budget, int(budget_bytes_abs))
    _lib.mosaic_set_ram_budget(h, budget)
    phases, eviction = {}, "none"
    K = np.empty((TPB, kv_dim), dtype=np.float32); V = np.empty_like(K)
    t0 = time.perf_counter()
    transferred = 0  # prefix KV stays in-context on the pinned backend (no transfer/restore)
    if boundary:
        _truncate_backend(be, boundary)  # drop stale cells >= boundary; keep prefix cells
    phases["restore_cached_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    logits = _prime(be, ids[boundary:])
    toks, next_logits = _greedy(be, gen1, logits)
    phases["prefill_gen1_s"] = time.perf_counter() - t0
    pos = be.position
    nblocks = pos // TPB
    tok_arr = (ctypes.c_int * len(ids))(*ids)
    _lib.mosaic_set_tokens(h, 0, tok_arr, len(ids))
    t0 = time.perf_counter()
    for l in range(n_layers):
        for b in range(nblocks):  # all blocks: prefix V rows are rewritten by llama during suffix prime
            Kb, Vb = be.get_kv_block(l, b)
            _lib.mosaic_put_block(h, 0, l, b, b * TPB, TPB, Kb.ctypes.data_as(_F32P), Vb.ctypes.data_as(_F32P))
    phases["snapshot_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    demoted = _lib.mosaic_enforce_budget(h)
    phases["demote_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    Z = np.zeros((TPB, kv_dim), dtype=np.float32)
    tier_counts, reclaimed_bytes = {}, 0
    for l in range(n_layers):
        for b in range(nblocks):
            tier = _meta_tier(h, 0, l, b)
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
            if tier != 0:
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
    info = {"arm": arm, "budget_bytes": int(budget),
            "reused_tokens": int(boundary), "primed_tokens": int(len(ids) - boundary),
            "phases_s": {kk: round(vv, 4) for kk, vv in phases.items()},
            "demoted": int(demoted), "eviction": eviction,
            "reclaimed_bytes": int(reclaimed_bytes),
            "tier_counts_after_demote": {str(k): v for k, v in tier_counts.items()},
            "ssd_bytes_written": int(st.get("ssd_bytes_written", 0)),
            "ssd_bytes_read": int(st.get("ssd_bytes_read", 0)),
            "blocks_snapshot": int(nblocks * n_layers),
            "transferred_blocks": int(transferred)}
    if old_h and old_h != h:
        _lib.mosaic_destroy(old_h)  # new handle holds full snapshot; caller stores it
    return toks + rest, info, h, (len(ids) // TPB) * TPB


def run_unmanaged_reuse(be: LlamaCppBackend, ids, max_tokens: int, boundary: int):
    """Sticky unmanaged turn: KV still in context; prime only the suffix."""
    _truncate_backend(be, boundary)
    logits = _prime(be, ids[boundary:])
    toks, _ = _greedy(be, max_tokens, logits)
    return toks, {"arm": "unmanaged", "reused_tokens": int(boundary),
                  "primed_tokens": int(len(ids) - boundary)}


def run_unmanaged(be: LlamaCppBackend, ids, max_tokens: int):
    logits = _prime(be, ids)
    toks, _ = _greedy(be, max_tokens, logits)
    return toks, {"arm": "unmanaged"}


class ServerState:
    def __init__(self, model, pool_size, n_threads, max_sessions=None, total_ram_budget_bytes=None, predictor=False, psi_budget=False, sticky_ttl=300, predictor_v2=False, slo_scheduling=False):
        self.model, self.pool_size = model, pool_size
        self.max_sessions = max_sessions or pool_size
        self.total_ram_budget_bytes = total_ram_budget_bytes
        self.predictor_on = predictor
        self.predictor_v2_on = predictor_v2
        self.psi_budget_on = psi_budget
        self.sticky_ttl = sticky_ttl
        self.slo_scheduling = bool(slo_scheduling)
        self.reqs_since_level = 0
        self._pool: queue.Queue = queue.Queue()
        self._all = []
        for _ in range(pool_size):
            be = LlamaCppBackend(model, n_ctx=N_CTX, threads=n_threads, tokens_per_block=TPB, kv_mmap=True)
            self._all.append(be); self._pool.put(be)
        self._lock = threading.Lock()
        self._session_cond = threading.Condition(self._lock)
        self._inflight = {}       # session_id -> 1 while a request is in flight
        self._session_stats = {}  # session_id -> counters
        self._waiters = []        # FIFO admission tickets: (ticket, slo_class)
        self._next_ticket = 0
        self._pinned = {}         # sticky session_id -> (backend, last_seen_ts)
        self._last_ids = {}       # session_id -> last prompt token ids (reuse telemetry)
        self._kv_cache = {}       # session_id -> {"handle","ids","boundary"} (sticky reuse)
        # predictor v2 state (causal; updated only from completed requests)
        self._reuse_ema = {}
        self._reuse_obs_sum = 0.0
        self._reuse_obs_count = 0
        self._phase_lengths = []
        self._last_budget_delta = 0.0
        self.predictor_log = []
        self._serving = None
        # live-demo state (metrics + pressure coupling)
        self.budget_frac = 0.35
        self.pressure_level = 0.0
        self.requests_total = 0
        self.demoted_total = 0
        self.ssd_written_total = 0
        self.ssd_read_total = 0
        self.history: list[dict] = []

    def effective_budget_frac(self):
        """Stage-2 PSI coupling (if enabled+available): level = max(manual,
        psi_level) with psi_level = clamp01(max(full60/5, some60/20)).
        Predictor v0 glide at manual 35% applies only when PSI is inactive."""
        frac = self.budget_frac
        psi_active = False
        if self.psi_budget_on:
            snap = md.psi_snapshot()
            if snap.get("available"):
                psi_active = True
                psi_level = min(1.0, max(snap.get("full_avg60", 0.0) / 5.0,
                                         snap.get("some_avg60", 0.0) / 20.0))
                level = max(self.pressure_level, psi_level)
                frac = round(max(0.2, min(1.0, 1.0 - 0.8 * level)), 3)
        if (self.predictor_on and not self.predictor_v2_on and not psi_active
                and abs(self.pressure_level - 0.35) < 1e-9 and self.reqs_since_level >= 12):
            prog = min(1.0, max(0.0, (self.reqs_since_level - 12) / 4.0))
            frac = max(0.2, round(0.72 - 0.28 * prog, 3))
        return frac

    # --- predictor v2 (Step 3c pilot; causal reuse+pressure forecast, class weights) ---
    def reuse_forecast(self, sid):
        with self._lock:
            if sid in self._reuse_ema:
                return self._reuse_ema[sid]
            if self._reuse_obs_count:
                return self._reuse_obs_sum / self._reuse_obs_count
            return 0.0

    def observe_reuse(self, sid, overlap, n_prompt):
        if sid.startswith("anon-") or n_prompt <= 0:
            return
        frac = overlap / n_prompt
        with self._lock:
            self._reuse_obs_sum += frac
            self._reuse_obs_count += 1
            prev = self._reuse_ema.get(sid)
            self._reuse_ema[sid] = frac if prev is None else 0.5 * prev + 0.5 * frac

    def note_budget_phase(self, completed_reqs, delta):
        with self._lock:
            if completed_reqs > 0:
                self._phase_lengths.append(int(completed_reqs))
                self._phase_lengths = self._phase_lengths[-8:]
            if delta:
                self._last_budget_delta = float(delta)

    def _forecast_next_budget(self, current_frac):
        with self._lock:
            lengths = list(self._phase_lengths)
            delta = self._last_budget_delta
            since = self.reqs_since_level
        if not lengths or delta == 0.0:
            return current_frac, False, 0.0
        L = sorted(lengths)[len(lengths) // 2]
        start = max(0, L - 2)
        if since < start:
            return current_frac, False, 0.0
        prog = min(1.0, (since - start) / 2.0)
        fc = max(0.05, min(1.0, current_frac + delta))
        return fc, True, prog

    def predictor_adjust(self, sid, slo_class, base_frac):
        """Causal v2 adjustment of the reactive budget for one request.
        Order (pre-freeze tuning; 0.5/0.75/0.9 weight + 0.5x-glide pilots evaluated):
        pressure-step glide -> class weight (interactive 1.0 / batch 0.75)
        -> reuse boost (+0.15 if p_reuse>=0.3), clamped [0.05, 1.0].
        w_B=0.75 least-bad; 0.5x glide gave same demotions/SSD and no p95I win
        (makespan slightly worse), so original glide retained. Frozen candidate.
        Logs inputs hash + both budgets."""
        import hashlib
        p_reuse = self.reuse_forecast(sid)
        fc, triggered, prog = self._forecast_next_budget(base_frac)
        adj = base_frac + (fc - base_frac) * prog if triggered else base_frac
        w_class = 0.75 if slo_class == "batch" else 1.0
        adj *= w_class
        if p_reuse >= 0.3:
            adj = min(1.0, adj + 0.15)
        adj = max(0.05, min(1.0, adj))
        inputs = {"sid": sid, "slo_class": slo_class, "base_frac": base_frac,
                  "p_reuse": round(p_reuse, 4), "phase_lengths": list(self._phase_lengths),
                  "reqs_since_level": self.reqs_since_level, "last_delta": self._last_budget_delta}
        ihash = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:12]
        info = {"p_reuse": round(p_reuse, 4), "budget_reactive": base_frac,
                "budget_predictive": round(adj, 4), "w_class": w_class,
                "forecast_triggered": bool(triggered),
                "forecast_budget": round(fc, 4) if triggered else None,
                "forecast_progress": round(prog, 3), "slo_class": slo_class,
                "inputs_hash": ihash}
        with self._lock:
            self.predictor_log.append({"ts": round(time.time(), 3), "session_id": sid, **info})
            self.predictor_log = self.predictor_log[-500:]
        return adj, info

    def record(self, info: dict):
        with self._lock:
            self.requests_total += 1
            self.reqs_since_level += 1
            self.demoted_total += int(info.get("demoted", 0))
            self.ssd_written_total += int(info.get("ssd_bytes_written", 0))
            self.ssd_read_total += int(info.get("ssd_bytes_read", 0))
            sid = info.get("session_id")
            if sid:
                ss = self._session_stats.setdefault(
                    sid, {"requests": 0, "demoted": 0, "ssd_bytes_written": 0})
                ss["requests"] += 1
                ss["demoted"] += int(info.get("demoted", 0))
                ss["ssd_bytes_written"] += int(info.get("ssd_bytes_written", 0))
            self.history.append({k: info.get(k) for k in
                                 ("arm", "latency_s", "demoted", "eviction", "ssd_bytes_written",
                                  "ssd_read", "tier_counts_after_demote", "budget_frac", "session_id")})
            self.history = self.history[-30:]

    def metrics(self):
        sq = {}
        try:
            sq = json.loads(Path("build/exp_ssd/pressure_status.json").read_text())
        except Exception:
            pass
        with self._lock:
            return {"requests_total": self.requests_total, "demoted_total": self.demoted_total,
                    "ssd_written_total": self.ssd_written_total, "ssd_read_total": self.ssd_read_total,
                    "budget_frac": self.budget_frac, "pressure_level": self.pressure_level,
                    "server_rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1),
                    "squeezer": sq, "psi": md.psi_snapshot(), "history": list(self.history),
                    "max_sessions": self.max_sessions,
                    "total_ram_budget_bytes": self.total_ram_budget_bytes,
                    "active_sessions": sorted(self._inflight),
                    "sessions": {k: dict(v) for k, v in self._session_stats.items()},
                    "pinned_sessions": sorted(self._pinned),
                    "predictor_v2": {"on": self.predictor_v2_on,
                                     "phase_lengths": list(self._phase_lengths),
                                     "last_budget_delta": self._last_budget_delta,
                                     "log_tail": list(self.predictor_log[-20:])}}

    def checkout(self):
        return self._pool.get(timeout=120)

    def checkin(self, be):
        _reset_backend(be)
        self._pool.put(be)

    def acquire_session(self, sid, timeout=120, slo_class="interactive"):
        """Admission: FIFO by default; when slo_scheduling is on, interactive
        requests may jump ahead of queued batch requests (batch never starved:
        only head-of-queue reordering by class, not preemption of in-flight)."""
        deadline = time.monotonic() + timeout
        with self._session_cond:
            ticket = self._next_ticket
            self._next_ticket += 1
            entry = (ticket, slo_class)
            self._waiters.append(entry)
            try:
                while True:
                    if self._waiters and sid not in self._inflight and len(self._inflight) < self.max_sessions:
                        # pick eligible head: FIFO, or interactive-first when enabled
                        head_idx = 0
                        if self.slo_scheduling:
                            # prefer first interactive waiter if head is batch
                            if self._waiters[0][1] != "interactive":
                                for i,(t,c) in enumerate(self._waiters):
                                    if c == "interactive":
                                        head_idx = i
                                        break
                        if self._waiters[head_idx][0] == ticket:
                            self._waiters.pop(head_idx)
                            self._inflight[sid] = 1
                            self._session_cond.notify_all()
                            return True
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    self._session_cond.wait(timeout=min(0.5, remaining))
            finally:
                for i, (t, _c) in enumerate(self._waiters):
                    if t == ticket:
                        self._waiters.pop(i)
                        self._session_cond.notify_all()
                        break

    # --- sticky session pinning (Step 3a: affinity + telemetry; KV reuse later) ---
    def _sweep_expired_pins(self):
        now = time.monotonic()
        expired = [sid for sid, (be, ts) in self._pinned.items() if now - ts > self.sticky_ttl]
        for sid in expired:
            be, _ = self._pinned.pop(sid)
            self._last_ids.pop(sid, None)
            kvent = self._kv_cache.pop(sid, None)
            if kvent and kvent.get("handle"):
                try: _lib.mosaic_destroy(kvent["handle"])
                except Exception: pass
            self.checkin(be)
        return expired

    def kv_entry(self, sid):
        with self._lock:
            ent = self._kv_cache.get(sid)
            return dict(ent) if ent else None

    def store_kv_entry(self, sid, handle, ids, boundary, snap_boundary=None):
        if sid.startswith("anon-"):
            return
        if snap_boundary is None:
            snap_boundary = int(boundary) if handle else 0
        with self._lock:
            self._kv_cache[sid] = {"handle": handle, "ids": list(ids),
                                   "boundary": int(boundary), "snap_boundary": int(snap_boundary)}

    def pinned_backend(self, sid):
        self._sweep_expired_pins()
        with self._lock:
            ent = self._pinned.get(sid)
            return ent[0] if ent else None

    def pin_backend(self, sid, be):
        with self._lock:
            self._pinned[sid] = (be, time.monotonic())

    def touch_pinned(self, sid):
        with self._lock:
            if sid in self._pinned:
                self._pinned[sid] = (self._pinned[sid][0], time.monotonic())

    def release_pinned(self, sid):
        with self._lock:
            ent = self._pinned.pop(sid, None)
            self._last_ids.pop(sid, None)
            kvent = self._kv_cache.pop(sid, None)
        if kvent and kvent.get("handle"):
            try: _lib.mosaic_destroy(kvent["handle"])
            except Exception: pass
        if ent:
            self.checkin(ent[0])
            return True
        return False

    def prefix_overlap(self, sid, ids):
        with self._lock:
            prev = self._last_ids.get(sid) or []
        n = 0
        for a, b in zip(prev, ids):
            if a != b:
                break
            n += 1
        return n

    def note_turn(self, sid, ids):
        if sid.startswith("anon-"):
            return
        with self._lock:
            self._last_ids[sid] = list(ids)

    def session_byte_cap(self):
        """Fixed fair share: aggregate cap / max_sessions (sum over sessions
        can never exceed the aggregate, regardless of arrival order)."""
        if not self.total_ram_budget_bytes:
            return None
        return self.total_ram_budget_bytes // max(1, self.max_sessions)

    def release_session(self, sid):
        with self._session_cond:
            self._inflight.pop(sid, None)
            self._session_cond.notify_all()

    def close_all(self):
        for be in self._all:
            try:
                be.close()
            except Exception:
                pass
        self._all.clear()


DASHBOARD_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>MOSAIC live pressure dashboard</title><style>
body{font-family:-apple-system,'Helvetica Neue',Arial,sans-serif;background:#FAF9F6;color:#191918;margin:2rem auto;max-width:1000px;padding:0 1rem}
h1{font-size:19px} .sub{color:#5E5D59;font-size:13px}
.card{background:#fff;border:1px solid #E6E4DD;border-radius:10px;padding:1rem 1.25rem;margin:1rem 0}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem}
.big{font-size:26px;font-weight:600} .lab{color:#5E5D59;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
input[type=range]{width:100%} button{background:#C85A32;color:#fff;border:0;border-radius:6px;padding:.5rem 1rem;font-size:14px;cursor:pointer}
table{border-collapse:collapse;width:100%;font-size:13px} th,td{border-bottom:1px solid #E6E4DD;padding:.3rem .5rem;text-align:right}
th:first-child,td:first-child{text-align:left} .accent{color:#C85A32;font-weight:600}
</style></head><body>
<h1>MOSAIC live pressure dashboard</h1>
<p class="sub">Real llama.cpp inference (patched libllama) with lossless KV offload/restore.
Pressure slider drives the external squeezer process (genuine OS RAM) and couples to MOSAIC's accounted budget.</p>
<div class="card"><div class="lab">External RAM pressure (squeezer)</div>
<input id="pressure" type="range" min="0" max="100" value="0">
<div id="pinfo">level 0% &middot; squeezer 0 MB &middot; budget 35%</div></div>
<div class="grid">
<div class="card"><div class="lab">Requests</div><div class="big" id="req">0</div></div>
<div class="card"><div class="lab">Demoted blocks</div><div class="big" id="dem">0</div></div>
<div class="card"><div class="lab">SSD written MB</div><div class="big" id="wr">0</div></div>
<div class="card"><div class="lab">Server RSS peak MB</div><div class="big" id="rss">0</div></div>
</div>
<div class="card"><b>Send test request</b> &nbsp;<button id="send">Generate (adaptive)</button>
<span id="last" class="sub"></span></div>
<div class="card"><div class="lab">Recent requests</div><table><thead><tr><th>arm</th><th>budget</th><th>latency s</th><th>demoted</th><th>eviction</th><th>SSD MB</th></tr></thead><tbody id="hist"></tbody></table></div>
<script>
const $=id=>document.getElementById(id);
async function poll(){try{const m=await(await fetch('/metrics')).json();
$('req').textContent=m.requests_total; $('dem').textContent=m.demoted_total.toLocaleString();
$('wr').textContent=(m.ssd_written_total/1e6).toFixed(1); $('rss').textContent=m.server_rss_peak_mb;
$('pinfo').textContent=`level ${Math.round(m.pressure_level*100)}% \\u00b7 squeezer ${m.squeezer.alloc_mb||0} MB (target ${m.squeezer.target_mb||0}) \\u00b7 budget ${Math.round(m.budget_frac*100)}%`;
if(document.activeElement!==$('pressure')) $('pressure').value=Math.round(m.pressure_level*100);
$('hist').innerHTML=m.history.slice(-8).reverse().map(h=>`<tr><td>${h.arm}</td><td>${h.budget_frac}</td><td>${h.latency_s}</td><td>${h.demoted}</td><td>${h.eviction}</td><td>${((h.ssd_bytes_written||0)/1e6).toFixed(1)}</td></tr>`).join('');
}catch(e){}}
$('pressure').addEventListener('change',e=>{fetch('/pressure',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({level:e.target.value/100})}).then(poll);});
$('send').addEventListener('click',async()=>{$('last').textContent='generating\\u2026';
const r=await(await fetch('/completion',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:'The history of the railway began in the early nineteenth century, when steam locomotives first carried passengers between industrial towns. '.repeat(4),arm:'adaptive',max_tokens:24})})).json();
$('last').textContent=r.error?('error: '+r.error):(`done ${r.latency_s}s, demoted ${r.demoted}, ${r.eviction}`); poll();});
setInterval(poll,1000); poll();
</script></body></html>"""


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
                                 "max_sessions": state.max_sessions,
                                 "total_ram_budget_bytes": state.total_ram_budget_bytes,
                                 "model": state.model, "tpb": TPB, "n_ctx": N_CTX})
            elif self.path == "/metrics":
                self._send(200, state.metrics())
            elif self.path == "/dashboard":
                _dash_file = Path(__file__).resolve().parent / "dashboard.html"
                body = _dash_file.read_bytes() if _dash_file.exists() else DASHBOARD_HTML.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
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
            if self.path == "/pressure":
                level = float(req.get("level", 0.0))
                level = max(0.0, min(1.0, level))
                target_mb = int(level * 6144)
                Path("build/exp_ssd").mkdir(parents=True, exist_ok=True)
                Path("build/exp_ssd/pressure_target_mb.txt").write_text(str(target_mb))
                old_frac = state.budget_frac
                new_frac = round(1.0 - level * 0.8, 3)  # level0->1.0 ample, level1->0.2 tight
                state.note_budget_phase(state.reqs_since_level, new_frac - old_frac)
                state.pressure_level = level
                state.reqs_since_level = 0
                state.budget_frac = new_frac
                return self._send(200, {"pressure_level": level, "squeezer_target_mb": target_mb,
                                        "budget_frac": state.budget_frac})
            if self.path == "/session/close":
                csid = str(req.get("session_id") or self.headers.get("X-Session-Id") or "")
                released = state.release_pinned(csid) if csid else False
                return self._send(200, {"session_id": csid, "released": released,
                                        "pinned_sessions": sorted(state._pinned)})
            if self.path != "/completion":
                return self._send(404, {"error": "not found"})
            prompt = req.get("prompt", "")
            max_tokens = int(req.get("max_tokens", 24))
            arm = req.get("arm", "adaptive")
            budget_frac = max(0.0, min(1.0, float(req.get("budget_frac", state.effective_budget_frac()))))
            if arm not in ("adaptive", "ssd", "unmanaged"):
                return self._send(400, {"error": f"unknown arm {arm!r}"})
            sid = str(req.get("session_id") or self.headers.get("X-Session-Id")
                      or f"anon-{uuid.uuid4().hex[:8]}")
            slo_class = str(req.get("slo_class", "interactive")).lower()
            if slo_class not in ("interactive", "batch"):
                slo_class = "interactive"
            pred_info = None
            if state.predictor_v2_on and arm == "adaptive":
                budget_frac, pred_info = state.predictor_adjust(sid, slo_class, budget_frac)
            if not state.acquire_session(sid, slo_class=slo_class):
                return self._send(503, {"error": "session admission timeout",
                                        "session_id": sid, "max_sessions": state.max_sessions})
            req_id = uuid.uuid4().hex[:12]
            rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            sticky = bool(req.get("sticky")) and not sid.startswith("anon-")
            be = None
            try:
                entry = state.kv_entry(sid) if sticky else None
                was_pinned = False
                if sticky:
                    be = state.pinned_backend(sid)
                    was_pinned = be is not None
                if be is None:
                    try:
                        be = state.checkout()
                    except Exception:
                        return self._send(503, {"error": "backend pool timeout", "session_id": sid})
                    if sticky:
                        state.pin_backend(sid, be)
                ids = be.tokenize(prompt)
                overlap = state.prefix_overlap(sid, ids)
                if len(ids) + max_tokens > N_CTX - 16:
                    return self._send(400, {"error": "prompt+max_tokens exceeds n_ctx"})
                reuse_bnd = 0
                if entry:
                    reuse_bnd = min(entry.get("boundary", 0), (overlap // TPB) * TPB,
                                    ((len(ids) - 1) // TPB) * TPB)
                use_reuse = bool(sticky and reuse_bnd >= TPB
                                 and (arm == "unmanaged" or (arm == "adaptive" and entry.get("handle"))))
                if was_pinned and not use_reuse:
                    _reset_backend(be)  # reused pin without KV reuse: clear stale KV/pos before re-prime
                if arm == "unmanaged":
                    if use_reuse:
                        toks, info = run_unmanaged_reuse(be, ids, max_tokens, reuse_bnd)
                    else:
                        toks, info = run_unmanaged(be, ids, max_tokens)
                    if sticky:
                        snap = (entry.get("snap_boundary", entry.get("boundary", 0))
                                if entry and entry.get("handle") else 0)
                        state.store_kv_entry(sid, entry.get("handle") if entry else None,
                                             ids, (len(ids) // TPB) * TPB, snap_boundary=snap)
                elif sticky and arm == "adaptive":
                    toks, info, _h, _nb = run_managed_reuse(
                        be, ids, arm, budget_frac, max_tokens, req_id, entry,
                        budget_bytes_abs=state.session_byte_cap())
                    state.store_kv_entry(sid, _h, ids, _nb, snap_boundary=_nb)
                else:
                    toks, info = run_managed(be, ids, arm, budget_frac, max_tokens, req_id,
                                             budget_bytes_abs=state.session_byte_cap())
                    if sticky:
                        state.store_kv_entry(sid, None, ids, (len(ids) // TPB) * TPB, snap_boundary=0)
                lat = time.perf_counter() - t_start
                info.update({"tokens": toks, "session_id": sid, "sticky": sticky,
                             "prefix_overlap_tokens": overlap,
                             "n_prompt_tokens": len(ids), "budget_frac": budget_frac,
                             "latency_s": round(lat, 4),
                             "throughput_tok_s": round(len(toks) / lat, 2) if lat > 0 else 0,
                             "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1),
                             "concurrency_model": "one backend instance per session; parallel decode across sessions"})
                if pred_info is not None:
                    info["predictor_v2"] = pred_info
                state.note_turn(sid, ids)
                state.observe_reuse(sid, overlap, len(ids))
                state.record(info)
                self._send(200, info)
            except Exception as e:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            finally:
                if be is not None:
                    if sticky:
                        state.touch_pinned(sid)
                    else:
                        state.checkin(be)
                state.release_session(sid)
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf"))
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--pool", type=int, default=2)
    ap.add_argument("--threads", type=int, default=None, help="llama threads per session context (default: cpu//pool)")
    ap.add_argument("--max-sessions", type=int, default=None, help="admission limit (default: pool size)")
    ap.add_argument("--total-ram-budget-mb", type=int, default=None, help="aggregate MOSAIC RAM cap in MB, split across active sessions")
    ap.add_argument("--predictor", action="store_true", help="enable v0 pressure-step forecaster (glide budget before forecast step)")
    ap.add_argument("--psi-budget", action="store_true", help="couple budget to Linux PSI when available (no-op off-Linux)")
    ap.add_argument("--sticky-ttl", type=int, default=300, help="pinned-session idle expiry seconds")
    ap.add_argument("--predictor-v2", action="store_true", help="enable v2 reuse+pressure forecast with SLO class weights (pilot)")
    ap.add_argument("--slo-scheduling", action="store_true", help="enable SLO-aware admission (interactive priority over queued batch)")
    a = ap.parse_args()
    if a.threads is None:
        a.threads = max(1, (os.cpu_count() or 4) // max(1, a.pool))
    Path("build/exp_ssd").mkdir(parents=True, exist_ok=True)
    state = ServerState(a.model, a.pool, a.threads, max_sessions=a.max_sessions,
                        total_ram_budget_bytes=(a.total_ram_budget_mb * 1_000_000 if a.total_ram_budget_mb else None),
                        predictor=a.predictor, psi_budget=a.psi_budget, sticky_ttl=a.sticky_ttl,
                        predictor_v2=a.predictor_v2, slo_scheduling=a.slo_scheduling)
    ThreadingHTTPServer.request_queue_size = 64  # accept backlog for many concurrent sessions
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(state))
    state._serving = srv
    print(f"mosaic_server on 127.0.0.1:{a.port} pool={a.pool} max_sessions={state.max_sessions} threads={a.threads} predictor={a.predictor} predictor_v2={a.predictor_v2} psi_budget={a.psi_budget} slo_scheduling={a.slo_scheduling} model={a.model}", flush=True)
    try:
        srv.serve_forever()
    finally:
        state.close_all()
        print("mosaic_server closed all backends cleanly", flush=True)


if __name__ == "__main__":
    main()
