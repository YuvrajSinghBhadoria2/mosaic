"""MOSAIC Python driver: Torchless decode + libmosaic KV tier orchestration.

Model of execution (honest, documented):
- One Torchless Fwd ctx holds the ACTIVE sequence's materialized KV window
  [layers][cap][kv_dim]. Attention reads the full prefix every step.
- Before a decode step for the active sequence, all its blocks are already
  materialized in the window (retained active set). Snapshot on switch-out
  copies KV from the window into MOSAIC blocks; the placement policy then
  demotes dormant blocks (compress / SSD / drop-for-recompute) under budget.
- Switch-in restores blocks into the window via get_block (decompress /
  SSD read / recompute replay callback), then decode continues appending.
- Recompute = valid prefix replay: a scratch Fwd replays token ids
  0..end-1 token-by-token through the real kernel; KV is copied out.
  A driver-side cache makes one replay produce all layers for a prefix
  length (single pass), afterwards sliced per block. Replay passes and
  tokens are counted and timed; nothing is fabricated.

All policies share the identical harness (snapshot/restore/switch code);
only the placement decision differs. Switch overhead is split into
snapshot / decide-place / restore timings per switch.
"""
from __future__ import annotations

import ctypes
import json
import os
import pathlib
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "torchless"
import sys
sys.path.insert(0, str(VENDOR))

MODEL_135M = os.environ.get(
    "MOSAIC_MODEL",
    "models/smollm2-135m-q8_0.gguf")

# ---- libmosaic ctypes -------------------------------------------------------
_libpath = ROOT / "libmosaic.dylib"
if not _libpath.exists():
    _libpath = ROOT / "libmosaic.so"  # Linux build artifact
_lib = ctypes.CDLL(str(_libpath))
_F32P = ctypes.POINTER(ctypes.c_float)
_CP = ctypes.c_void_p
try:
    _lib.mosaic_accel_kernel_ok.restype = ctypes.c_int
    _lib.mosaic_accel_kernel_ok.argtypes = []
except AttributeError:
    pass  # older libmosaic: gate falls back to unverified -> refuse accel path
try:
    _lib.mosaic_psi_snapshot_json.restype = ctypes.c_int
    _lib.mosaic_psi_snapshot_json.argtypes = [ctypes.c_char_p, ctypes.c_int]
except AttributeError:
    pass  # older libmosaic: PSI snapshot unavailable


def psi_snapshot():
    """Linux PSI snapshot dict (available=false off-Linux / on older libs)."""
    try:
        buf = ctypes.create_string_buffer(1024)
        n = _lib.mosaic_psi_snapshot_json(buf, 1024)
        return json.loads(buf.value.decode()) if n > 0 else {"available": False}
    except Exception:
        return {"available": False}
_lib.mosaic_create.restype = _CP
_lib.mosaic_create.argtypes = [ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
for _f in ("mosaic_put_block", "mosaic_get_block"):
    getattr(_lib, _f).restype = ctypes.c_int
_lib.mosaic_put_block.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, _F32P, _F32P]
_lib.mosaic_get_block.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, _F32P, _F32P]
_lib.mosaic_get_meta.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int,
                                 ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                 ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                 ctypes.POINTER(ctypes.c_ulonglong), ctypes.POINTER(ctypes.c_ulonglong)]
_lib.mosaic_get_meta.restype = ctypes.c_int
_lib.mosaic_move_block.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
_lib.mosaic_move_block.restype = ctypes.c_int
_lib.mosaic_enforce_budget.argtypes = [_CP]
_lib.mosaic_enforce_budget.restype = ctypes.c_int
_lib.mosaic_ram_used.restype = ctypes.c_ulonglong
_lib.mosaic_ssd_used.restype = ctypes.c_ulonglong
_lib.mosaic_ram_used.argtypes = [_CP]
_lib.mosaic_ssd_used.argtypes = [_CP]
_lib.mosaic_over_budget.restype = ctypes.c_int
_lib.mosaic_over_budget.argtypes = [_CP]
_lib.mosaic_block_count.restype = ctypes.c_int
_lib.mosaic_block_count.argtypes = [_CP]
_lib.mosaic_stats_json.restype = ctypes.c_int
_lib.mosaic_stats_json.argtypes = [_CP, ctypes.c_char_p, ctypes.c_int]
_lib.mosaic_decision_log.restype = ctypes.c_int
_lib.mosaic_decision_log.argtypes = [_CP, ctypes.c_char_p, ctypes.c_int]
_lib.mosaic_set_tokens.argtypes = [_CP, ctypes.c_ulonglong, ctypes.POINTER(ctypes.c_int), ctypes.c_int]
_lib.mosaic_erase_sequence.argtypes = [_CP, ctypes.c_ulonglong]
_lib.mosaic_erase_block.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int]
_lib.mosaic_erase_block.restype = ctypes.c_int
_lib.mosaic_set_ram_budget.argtypes = [_CP, ctypes.c_ulonglong]
_lib.mosaic_set_allow_lossy.argtypes = [_CP, ctypes.c_int]
_lib.mosaic_set_min_residency.argtypes = [_CP, ctypes.c_ulonglong]
_lib.mosaic_destroy.argtypes = [_CP]
_lib.mosaic_observe_recompute.argtypes = [_CP, ctypes.c_ulonglong, ctypes.c_double]

RECOMPUTE_FN = ctypes.CFUNCTYPE(
    ctypes.c_int, _CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, _F32P, _F32P)

TIER_RAM, TIER_COMP, TIER_SSD, TIER_DROP = 0, 1, 2, 3
CODEC_RAW, CODEC_ZLIB, CODEC_FP16, CODEC_INT8 = 0, 1, 2, 3

POLICIES = ("ram_only", "static_ssd", "static_zlib", "static_fp16",
            "static_int8", "static_recompute", "adaptive")


class MosaicError(RuntimeError):
    pass


def accel_kernel_ok() -> bool:
    """AUD-17 gate: True only if AVX2+F16C+FMA verified via libmosaic.

    Unknown/unverified counts as False (header contract in hwinfo.hpp):
    the Torchless kernel is built -mavx2 -mf16c -mfma, so running it
    without these features risks SIGILL instead of a clean error.
    """
    fn = getattr(_lib, "mosaic_accel_kernel_ok", None)
    if fn is None:
        return False
    try:
        return int(fn()) == 1
    except Exception:
        return False


def require_accel_kernel(ok=None) -> None:
    """Raise a clean MosaicError (never SIGILL) if SIMD requirements unmet."""
    if ok is None:
        ok = accel_kernel_ok()
    if not ok:
        raise MosaicError(
            "Torchless kernel requires AVX2+F16C+FMA CPU features "
            "(verified via mosaic_accel_kernel_ok); refusing to start "
            "accelerated decode on this machine")


class Session:
    """One model + one active ctx + one scratch ctx (replay) + libmosaic."""

    def __init__(self, model_path=MODEL_135M, cap=4096, threads=4,
                 ram_budget_bytes=1 << 62, tokens_per_block=16,
                 ssd_dir=None, allow_lossy=False, min_residency=2,
                 ssd_nocache=False):
        require_accel_kernel()  # AUD-17: clean error before any AVX2 kernel load
        from model import Model
        from kernels.q8lib import Fwd, set_threads
        self.model = Model(model_path, lazy=True)
        self.threads = set_threads(threads)
        self.fwd = Fwd(self.model, cap=cap)
        self.scratch = Fwd(self.model, cap=cap)
        self.cap = cap
        self.kv_dim = self.fwd.kv_dim()
        self.n_layers = self.model.block_count
        self.tokens_per_block = tokens_per_block
        self.ssd_dir = ssd_dir or str(ROOT / "build" / "mosaic_ssd")
        self.h = _lib.mosaic_create(
            ctypes.c_ulonglong(ram_budget_bytes), self.ssd_dir.encode(),
            self.kv_dim, self.n_layers, tokens_per_block, 1,
            1 if ssd_nocache else 0)
        if not self.h:
            raise MosaicError("mosaic_create failed")
        _lib.mosaic_set_allow_lossy(self.h, 1 if allow_lossy else 0)
        _lib.mosaic_set_min_residency(self.h, int(min_residency))
        self.seqs = {}          # seq -> {"tokens": [...], "len": int, "generated": [...]}
        self.int8_layers = set()  # layer-selective INT8 experiment hook ("int8_layers" policy)
        self.fp16_layers = set()  # layer-selective FP16 experiment hook ("fp16_layers" policy)
        self.tok_cutoff = None    # if set, selective codecs apply only to blocks with token_start < cutoff
        self.active = None
        self.replay_passes = 0
        self.replay_tokens = 0
        self.replay_seconds = 0.0
        self._replay_cache = {}  # legacy (unused; see _scratch_state)
        self._scratch_state = {"seq": None, "len": 0, "K": None, "V": None}
        self._recompute_cb = RECOMPUTE_FN(self._recompute_impl)
        _lib.mosaic_set_recompute.argtypes = [_CP, RECOMPUTE_FN, _CP]
        _lib.mosaic_set_recompute(self.h, self._recompute_cb, None)
        self.switch_log = []
        self._demoted = set()  # (layer, blk) currently non-RAM (tiered-decode cache)

    # -- recompute callback (valid prefix replay on scratch ctx) -------------
    def _ensure_replayed(self, seq, upto):
        """Ensure scratch ctx has replayed tokens[0:upto] for seq (incrementally
        extended when possible). Returns (K,V) views [L][upto][kv] (copies).
        Only newly-fed tokens count as replay work (timed honestly)."""
        toks = self.seqs[seq]["tokens"]
        if len(toks) < upto:
            raise MosaicError(f"recompute needs {upto} tokens, seq {seq} has {len(toks)}")
        st = self._scratch_state
        if st["seq"] != seq or st["len"] > upto:
            # (re)start scratch for this seq from position 0
            self.scratch.reset()
            st["seq"] = seq; st["len"] = 0
            st["K"] = np.empty((self.n_layers, max(upto, 1), self.kv_dim), dtype=np.float32)
            st["V"] = np.empty_like(st["K"])
            start = 0
        elif st["len"] < upto:
            # extend existing scratch state; grow cache arrays if needed
            if st["K"].shape[1] < upto:
                K = np.empty((self.n_layers, upto, self.kv_dim), dtype=np.float32)
                V = np.empty_like(K)
                K[:, :st["len"]] = st["K"][:, :st["len"]]
                V[:, :st["len"]] = st["V"][:, :st["len"]]
                st["K"], st["V"] = K, V
            start = st["len"]
        else:
            return st["K"][:, :upto].copy(), st["V"][:, :upto].copy()
        t0 = time.perf_counter()
        for pos in range(start, upto):
            self.scratch.step(int(toks[pos]), pos)
        dt = time.perf_counter() - t0
        if upto > start:
            self.replay_passes += 1
            self.replay_tokens += (upto - start)
            self.replay_seconds += dt
            for l in range(self.n_layers):
                st["K"][l, start:upto] = self.scratch.kcache_array(l, self.cap, self.kv_dim)[start:upto]
                st["V"][l, start:upto] = self.scratch.vcache_array(l, self.cap, self.kv_dim)[start:upto]
            st["len"] = upto
        return st["K"][:, :upto].copy(), st["V"][:, :upto].copy()

    def _replay_prefix(self, seq, upto):
        return self._ensure_replayed(seq, upto)

    def _recompute_impl(self, _user, seq, tok_start, tok_count, n_layers, kv_dim, k_out, v_out):
        try:
            end = tok_start + tok_count
            K, V = self._ensure_replayed(seq, end)
            ko = np.ctypeslib.as_array(k_out, shape=(n_layers, tok_count, kv_dim))
            vo = np.ctypeslib.as_array(v_out, shape=(n_layers, tok_count, kv_dim))
            ko[:] = K[:, tok_start:end, :]
            vo[:] = V[:, tok_start:end, :]
            return 1
        except Exception as e:  # never fabricate: report failure to manager
            print(f"[mosaic] recompute failed seq={seq}: {e}")
            return 0

    # -- sequence management ---------------------------------------------------
    def new_sequence(self, seq, prompt_tokens):
        self.seqs[seq] = {"tokens": list(prompt_tokens), "len": 0, "generated": []}
        arr = (ctypes.c_int * len(prompt_tokens))(*[int(t) for t in prompt_tokens])
        _lib.mosaic_set_tokens(self.h, int(seq), arr, len(prompt_tokens))
        self._replay_cache.pop(seq, None)

    def _blocks_for(self, seq):
        """All (layer, block_idx, token_start, token_count) for seq length."""
        n = self.seqs[seq]["len"]
        out = []
        b = 0
        while b * self.tokens_per_block < n:
            ts = b * self.tokens_per_block
            tc = min(self.tokens_per_block, n - ts)
            for l in range(self.n_layers):
                out.append((l, b, ts, tc))
            b += 1
        return out

    def snapshot_active(self):
        """Copy active ctx KV window → MOSAIC RAM blocks. Returns seconds."""
        seq = self.active
        t0 = time.perf_counter()
        for (l, b, ts, tc) in self._blocks_for(seq):
            K = np.ascontiguousarray(self.fwd.kcache_array(l, self.cap, self.kv_dim)[ts:ts+tc])
            V = np.ascontiguousarray(self.fwd.vcache_array(l, self.cap, self.kv_dim)[ts:ts+tc])
            # erase any prior version of this block (length grew)
            _lib.mosaic_erase_block(self.h, int(seq), int(l), int(b))
            ok = _lib.mosaic_put_block(self.h, int(seq), int(l), int(b), int(ts), int(tc),
                                       K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
            if not ok:
                raise MosaicError(f"snapshot put failed seq={seq} layer={l} blk={b}")
            self._demoted.discard((l, b))
        return time.perf_counter() - t0

    def place_dormant(self, seq, policy):
        """Apply placement policy to seq's blocks. Returns (seconds, n_moved)."""
        t0 = time.perf_counter()
        blocks = [(l, b) for (l, b, _, _) in self._blocks_for(seq)]
        demoted = 0
        if policy == "ram_only":
            pass
        elif policy == "static_ssd":
            for (l, b) in blocks:
                demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_SSD, CODEC_RAW)
        elif policy == "static_zlib":
            for (l, b) in blocks:
                demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_COMP, CODEC_ZLIB)
        elif policy == "static_fp16":
            for (l, b) in blocks:
                demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_COMP, CODEC_FP16)
        elif policy == "static_int8":
            for (l, b) in blocks:
                demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_COMP, CODEC_INT8)
        elif policy == "int8_layers":
            # Layer-selective INT8: only blocks in self.int8_layers are compressed
            # (sensitivity mapping / quality-gated placement experiments).
            # tok_cutoff (if set) additionally restricts to old blocks (ts < cutoff).
            for (l, b) in blocks:
                if l in self.int8_layers and (self.tok_cutoff is None or b * self.tokens_per_block < self.tok_cutoff):
                    demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_COMP, CODEC_INT8)
        elif policy == "fp16_layers":
            for (l, b) in blocks:
                if l in self.fp16_layers and (self.tok_cutoff is None or b * self.tokens_per_block < self.tok_cutoff):
                    demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_COMP, CODEC_FP16)
        elif policy == "static_recompute":
            for (l, b) in blocks:
                demoted += _lib.mosaic_move_block(self.h, int(seq), int(l), int(b), TIER_DROP, CODEC_RAW)
        elif policy == "adaptive":
            demoted = _lib.mosaic_enforce_budget(self.h)
        else:
            raise ValueError(f"unknown policy {policy}")
        return time.perf_counter() - t0, demoted

    def restore(self, seq):
        """Materialize seq blocks into a freshly reset active ctx window."""
        # AUD-24 invariant guard: len must not exceed retained tokens.
        if self.seqs[seq]["len"] > len(self.seqs[seq]["tokens"]):
            raise MosaicError(
                f"restore invariant broken seq={seq}: len={self.seqs[seq]['len']} > "
                f"len(tokens)={len(self.seqs[seq]['tokens'])} "
                "(decode_tiered must append generated tokens; see AUD-24)")
        t0 = time.perf_counter()
        self.fwd.reset()
        n = self.seqs[seq]["len"]
        b = 0
        while b * self.tokens_per_block < n:
            ts = b * self.tokens_per_block
            tc = min(self.tokens_per_block, n - ts)
            K = np.empty((tc, self.kv_dim), dtype=np.float32)
            V = np.empty_like(K)
            for l in range(self.n_layers):
                ok = _lib.mosaic_get_block(self.h, int(seq), int(l), int(b),
                                           K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                if not ok:
                    raise MosaicError(f"restore get failed seq={seq} layer={l} blk={b}")
                self.fwd.kcache_array(l, self.cap, self.kv_dim)[ts:ts+tc] = K
                self.fwd.vcache_array(l, self.cap, self.kv_dim)[ts:ts+tc] = V
            b += 1
        # AUD-20: refresh logits for the restored sequence. KV writes above do
        # not update the engine logits buffer, which still holds the previous
        # sequence's last-step logits. Re-stepping the last fed token at its
        # own position idempotently overwrites the identical KV slot and
        # recomputes this sequence's logits; when pending was never primed
        # (switch-before-first-generation), also prime it from that result.
        if n > 0:
            last_tok = int(self.seqs[seq]["tokens"][n - 1])
            nxt = self.fwd.step(last_tok, n - 1)
            if self.seqs[seq].get("pending") is None:
                self.seqs[seq]["pending"] = int(nxt)
        return time.perf_counter() - t0

    def switch_to(self, seq, policy):
        """Snapshot+place current (if any), restore target. Logs split timings."""
        rec = {"to_seq": seq}
        if self.active is not None and self.active != seq:
            rec["snapshot_s"] = self.snapshot_active()
            dt, moved = self.place_dormant(self.active, policy)
            rec["place_s"], rec["placed"] = dt, moved
        rec["restore_s"] = self.restore(seq)
        rec["total_s"] = rec.get("snapshot_s", 0.0) + rec.get("place_s", 0.0) + rec["restore_s"]
        self.active = seq
        self.switch_log.append(rec)
        return rec

    # -- decode ------------------------------------------------------------------
    def prefill(self, seq):
        """Run prompt tokens through active ctx (must be switched/restored first
        with len=0) then set len. For a fresh sequence: reset + replay prompt."""
        toks = self.seqs[seq]["tokens"]
        self.fwd.reset()
        for pos, tok in enumerate(toks):
            self.fwd.step(int(tok), pos)
        self.seqs[seq]["len"] = len(toks)
        self.active = seq

    def step_generated(self, seq):
        """One greedy step: append argmax token, return (token, seconds, logits_maxdiff_hint)."""
        assert self.active == seq
        pos = self.seqs[seq]["len"]
        t0 = time.perf_counter()
        # prompt tokens already fed; generated token fed on PREVIOUS call end?
        # Convention: self.seqs[seq]["pending"] = next token to feed.
        tok = self.seqs[seq].setdefault("pending", None)
        if tok is None:
            # first generated token = argmax of logits after prompt
            logits = self.fwd.logits().copy()
            tok = int(np.argmax(logits))
        nxt = self.fwd.step(int(tok), pos)
        self.seqs[seq]["tokens"].append(int(tok))
        self.seqs[seq]["generated"].append(int(tok))
        self.seqs[seq]["len"] = pos + 1
        self.seqs[seq]["pending"] = int(nxt)
        arr = (ctypes.c_int * len(self.seqs[seq]["tokens"]))(*[int(t) for t in self.seqs[seq]["tokens"]])
        _lib.mosaic_set_tokens(self.h, int(seq), arr, len(self.seqs[seq]["tokens"]))
        _ = time.perf_counter() - t0
        return int(tok), time.perf_counter() - t0

    # -- tiered active decode (Exp A/B/C: single sequence, budget during decode) --
    def _meta(self, seq, layer, blk):
        ts = tc = tier = codec = None
        rb = sb = ctypes.c_ulonglong(0)
        tsv, tcv, tiv, cov = (ctypes.c_int(0) for _ in range(4))
        ok = _lib.mosaic_get_meta(self.h, int(seq), int(layer), int(blk),
                                  ctypes.byref(tsv), ctypes.byref(tcv),
                                  ctypes.byref(tiv), ctypes.byref(cov),
                                  ctypes.byref(rb), ctypes.byref(sb))
        if not ok:
            return None
        return {"token_start": tsv.value, "token_count": tcv.value,
                "tier": tiv.value, "codec": cov.value,
                "ram_bytes": rb.value, "ssd_bytes": sb.value}

    def snapshot_block(self, seq, layer, blk, ts, tc):
        K = np.ascontiguousarray(self.fwd.kcache_array(layer, self.cap, self.kv_dim)[ts:ts+tc])
        V = np.ascontiguousarray(self.fwd.vcache_array(layer, self.cap, self.kv_dim)[ts:ts+tc])
        _lib.mosaic_erase_block(self.h, int(seq), int(layer), int(blk))
        ok = _lib.mosaic_put_block(self.h, int(seq), int(layer), int(blk), int(ts), int(tc),
                                   K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
        if not ok:
            raise MosaicError(f"snapshot_block failed seq={seq} layer={layer} blk={blk}")

    def zero_window_block(self, layer, ts, tc):
        self.fwd.kcache_array(layer, self.cap, self.kv_dim)[ts:ts+tc] = 0.0
        self.fwd.vcache_array(layer, self.cap, self.kv_dim)[ts:ts+tc] = 0.0

    def _refresh_demoted(self, seq):
        """AUD-03: recompute the _demoted cache from manager metas for `seq`.

        place_block maintains _demoted, but the switch path (place_dormant)
        demotes blocks without updating it, so mixed switch->tiered use in
        one Session left the cache stale and materialize_prefix could skip
        restoring non-RAM blocks. Recomputing from _meta at decode_tiered
        entry makes the cache a derived view, not trusted state.
        """
        tpb = self.tokens_per_block
        n = max(self.seqs[seq]["len"], len(self.seqs[seq]["tokens"]))
        nb = (n + tpb - 1) // tpb
        for b in range(nb):
            for l in range(self.n_layers):
                m = self._meta(seq, l, b)
                if m is not None and m["tier"] != TIER_RAM:
                    self._demoted.add((l, b))
                else:
                    self._demoted.discard((l, b))

    def materialize_prefix(self, seq, upto):
        """Restore every completed block fully before `upto` from its tier into
        the ctx window. RAM-tier blocks are already valid in-window (skipped).
        Blocks demoted to non-RAM tiers had their window slots zeroed at
        placement time, so restoration here is genuine (not a stale copy)."""
        tpb = self.tokens_per_block
        if not self._demoted:
            return  # nothing demoted: window already valid (fast path, C2 fix)
        nb = upto // tpb
        K = np.empty((tpb, self.kv_dim), dtype=np.float32)
        V = np.empty_like(K)
        for b in range(nb):
            ts = b * tpb
            for l in range(self.n_layers):
                if (l, b) not in self._demoted:
                    continue
                ok = _lib.mosaic_get_block(self.h, int(seq), int(l), int(b),
                                           K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                if not ok:
                    raise MosaicError(f"materialize failed seq={seq} layer={l} blk={b}")
                self.fwd.kcache_array(l, self.cap, self.kv_dim)[ts:ts+tpb] = K
                self.fwd.vcache_array(l, self.cap, self.kv_dim)[ts:ts+tpb] = V

    def place_block(self, seq, blk, policy, budget_bytes=None):
        """Snapshot completed block `blk` (all layers) from window + place it.
        Non-RAM placements zero the window slots (honest demotion)."""
        tpb = self.tokens_per_block
        ts = blk * tpb
        if budget_bytes is not None and policy == "adaptive":
            self.set_budget(budget_bytes)
        for l in range(self.n_layers):
            self.snapshot_block(seq, l, blk, ts, tpb)
        if policy == "adaptive":
            _lib.mosaic_enforce_budget(self.h)
        else:
            tier_codec = {"static_ssd": (TIER_SSD, CODEC_RAW),
                          "static_zlib": (TIER_COMP, CODEC_ZLIB),
                          "static_fp16": (TIER_COMP, CODEC_FP16),
                          "static_int8": (TIER_COMP, CODEC_INT8),
                          "static_recompute": (TIER_DROP, CODEC_RAW),
                          "ram_only": None}
            if policy not in tier_codec:
                raise ValueError(f"unknown tiered policy {policy}")
            tc = tier_codec[policy]
            if tc is not None:
                for l in range(self.n_layers):
                    ok = _lib.mosaic_move_block(self.h, int(seq), int(l), int(blk), tc[0], tc[1])
                    if not ok:
                        raise MosaicError(f"place_block move failed seq={seq} blk={blk} policy={policy}")
        if policy != "ram_only":
            # zero window slots for blocks no longer RAM-resident (per-layer meta)
            for l in range(self.n_layers):
                m = self._meta(seq, l, blk)
                if m is not None and m["tier"] != TIER_RAM:
                    self.zero_window_block(l, ts, tpb)
                    self._demoted.add((l, blk))
                else:
                    self._demoted.discard((l, blk))

    def decode_tiered(self, seq, policy, gen_n, budget_at,
                      record_logits=False, prompt_already_fed=False):
        """Single-sequence decode with budget enforcement during decode (A/B/C).
        Feeds prompt tokens (unless prompt_already_fed) then gen_n greedy steps.
        budget_at(gen_pos) -> budget bytes or None (ram_only ignores).
        Returns dict with generated tokens, step times, accounted samples,
        logits list (optional), time_to_replan_tokens (first gen pos where
        accounted<=budget after a budget decrease; tracked by caller via samples).
        NOTE: static_recompute + tiered active decode replays the prefix on
        (nearly) every step after demotion — O(n^2); callers must bound gen_n.
        """
        self._refresh_demoted(seq)  # AUD-03 defense-in-depth at tiered entry
        toks = self.seqs[seq]["tokens"]
        step_times = []
        token_times = []  # wall-clock (rel. t_start) at each token emission
        accounted = []
        logits_list = []
        generated = []
        if not prompt_already_fed:
            self.fwd.reset()
            self.seqs[seq]["len"] = 0
            self.active = seq
        pos = self.seqs[seq]["len"]
        total_feed = list(toks)  # prompt tokens to feed first
        prompt_len = len(total_feed)  # AUD-24: stable fed_gen threshold (toks grows as generated are appended)
        gen_done = 0
        pending = None
        t_start = time.perf_counter()
        while gen_done < gen_n or pos < len(total_feed):
            if pos < len(total_feed):
                tok = int(total_feed[pos])
            else:
                if pending is None:
                    pending = int(np.argmax(self.fwd.logits()))
                tok = int(pending)
            if policy != "ram_only":
                self.materialize_prefix(seq, pos)
            t0 = time.perf_counter()
            nxt = self.fwd.step(tok, pos)
            step_times.append(time.perf_counter() - t0)
            token_times.append(time.perf_counter() - t_start)
            if record_logits:
                logits_list.append(self.fwd.logits().copy())
            fed_gen = pos >= prompt_len
            if fed_gen:
                generated.append(tok)
                # AUD-24: maintain len == len(tokens) invariant for restore()
                self.seqs[seq]["tokens"].append(int(tok))
                gen_done += 1
                pending = int(nxt)
            pos += 1
            self.seqs[seq]["len"] = pos
            if pos < len(total_feed) or fed_gen:
                # keep MOSAIC token store current (recompute validity)
                cur = list(total_feed) + generated
                arr = (ctypes.c_int * len(cur))(*[int(t) for t in cur])
                _lib.mosaic_set_tokens(self.h, int(seq), arr, len(cur))
            if policy != "ram_only" and pos % self.tokens_per_block == 0 and pos > 0:
                blk = pos // self.tokens_per_block - 1
                gen_pos = max(0, pos - len(total_feed))
                b = budget_at(gen_pos) if budget_at else None
                self.place_block(seq, blk, policy, b)
            accounted.append(int(_lib.mosaic_ram_used(self.h)))
            if pos >= len(total_feed) and gen_done >= gen_n:
                break
        # AUD-25: sync exit state back to the seq record so a subsequent
        # step_generated() continues from tiered decode instead of re-feeding
        # a stale pending token. `pending` here is the next token to feed
        # (argmax after the last fed token), matching step_generated's contract.
        if generated:
            self.seqs[seq].setdefault("generated", []).extend(int(t) for t in generated)
        if pending is not None:
            self.seqs[seq]["pending"] = int(pending)
        return {"generated": generated, "step_times_s": step_times,
                "token_times_s": token_times,
                "accounted_samples": accounted,
                "logits": logits_list,
                "wall_s": time.perf_counter() - t_start,
                "tokens_fed": pos}

    # -- misc ----------------------------------------------------------------------
    def stats(self):
        buf = ctypes.create_string_buffer(4096)
        _lib.mosaic_stats_json(self.h, buf, 4096)
        return json.loads(buf.value.decode())

    def decision_log(self):
        # RES-01 follow-up: 1MiB buffer truncated logs at ~7205 decisions,
        # hiding later tier choices. 16MiB covers full workload runs.
        buf = ctypes.create_string_buffer(1 << 24)
        _lib.mosaic_decision_log(self.h, buf, 1 << 24)
        return buf.value.decode()

    def set_budget(self, nbytes):
        _lib.mosaic_set_ram_budget(self.h, ctypes.c_ulonglong(int(nbytes)))

    def close(self):
        if self.h is not None:
            _lib.mosaic_destroy(self.h)
            self.h = None
        # Free native decode contexts. Each Session holds two Fwd ctxs
        # (fwd + scratch; ~188MB each at cap=4096 for KV caches) and nothing
        # ever called q8_ctx_free (bound in q8lib, but Fwd has no __del__/
        # teardown), leaking ~377MB per Session: 7 sessions/rep gave a
        # measured +2.6GB RSS/rep on Linux, OOM-killing multi-rep runs at
        # rep 3-4 (8-12GiB VMs). Release explicitly; semantics unchanged.
        from kernels.q8lib import lib as _q8
        for f in (getattr(self, "fwd", None), getattr(self, "scratch", None)):
            if f is None:
                continue
            ctx = getattr(f, "ctx", None)
            if ctx:
                _q8.q8_ctx_free(ctx)
                f.ctx = None
            f._keep = []
        self.fwd = None
        self.scratch = None
        g = getattr(getattr(self, "model", None), "g", None)
        if g is not None:
            try:
                g.close()
            except Exception:
                pass


def tokenize(model_path, text):
    from tokenizer import Tokenizer
    from gguf import GGUF
    g = GGUF(model_path)
    return Tokenizer(g).encode(text)
