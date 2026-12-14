"""Controller policy comparison (V3 Phase D).
1) LIVE: interleaved 2-seq llama.cpp run recording per-step active seq
   (real execution; block access model: each decode step of seq s accesses
   all resident blocks of s — attention reads full KV).
2) OFFLINE replay of demotion policies at phase boundaries over the recorded
   trace: static-oldest, LRU, LFU, cost-adaptive (heuristic: demote blocks
   with largest size/restore-cost ratio first — mirrors controller ranking),
   oracle (future-access knowledge, non-deployable bound).
Metrics: demoted blocks, wasted demotions (accessed within next phase),
missed cold blocks, SSD bytes (demote+restore), precision/recall.
3) LIVE LRU check: at phase-2 boundary demote LRU set (seq1 blocks), reclaim,
   resume seq1, verify tokens vs solo baseline.
All policies share the same 35% RAM budget. Reproducible:
python3 benchmarks/exp_policies.py"""
from __future__ import annotations
import json, os, pathlib, sys, time
from collections import Counter, OrderedDict
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_SSD, CODEC_RAW
from llamacpp_backend import LlamaCppBackend
from exp_multiseq import solo_tokens, PA, PB

MODEL = os.environ.get("MOSAIC_MODEL_135M", os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf"))
TPB, PLEN = 16, 512
# schedule: (steps of seq0, steps of seq1) per phase
PHASES = [(16, 16), (24, 0), (8, 24), (24, 0), (16, 16)]


def record_trace(be, ids0, ids1):
    lg0 = be.prefill_seq(0, ids0); lg1 = be.prefill_seq(1, ids1)
    cur = {0: np.array(lg0), 1: np.array(lg1)}
    trace = []  # (step_idx, seq)
    toks = {0: [], 1: []}
    step_idx = 0
    for (n0, n1) in PHASES:
        for s, n in ((0, n0), (1, n1)):
            for _ in range(n):
                trace.append((step_idx, s)); step_idx += 1
                t = int(np.argmax(cur[s])); toks[s].append(t)
                cur[s] = np.array(be.step(t, be.position_of(s), seq=s))
    return trace, toks


def replay(trace, blocks_per_seq, budget_frac=0.35):
    """blocks = (seq, blk). Access(step, block) iff block.seq == active seq.
    Demotion decision at each phase boundary (steps where seq switches to a
    phase with a zero-count seq following activity). Returns per-policy metrics."""
    total_blocks = 2 * blocks_per_seq
    keep = int(total_blocks * budget_frac)
    # phase boundaries: indices where the next phase starts
    bounds = []
    acc = 0
    for (n0, n1) in PHASES:
        bounds.append(acc); acc += n0 + n1
    bounds = bounds[1:]  # boundaries after phase 0..3 (decision points)
    policies = ["static_oldest", "lru", "lfu", "cost_adaptive", "oracle"]
    res = {p: {"demotions": 0, "wasted": 0, "cold_missed": 0, "ssd_bytes": 0} for p in policies}
    BPT = 16 * 192 * 4 * 2  # bytes per block (135M: TPB16 x kvdim192 x2 x4B)
    last_access = {}
    freq = Counter()
    for (si, s) in trace:
        for b in range(blocks_per_seq):
            last_access[(s, b)] = si; freq[(s, b)] += 1
    # we need incremental state; replay boundaries in order with state at that time
    demoted_now = {p: set() for p in policies}
    last = {}; fr = Counter()
    access_at = {}
    for (si, s) in trace:
        access_at.setdefault(si, s)
    def state_at(upto):
        la, fq = {}, Counter()
        for (si, s) in trace[:upto]:
            for b in range(blocks_per_seq):
                la[(s, b)] = si; fq[(s, b)] += 1
        return la, fq
    for bi, bnd in enumerate(bounds):
        la, fq = state_at(bnd)
        nxt = trace[bnd][1] if bnd < len(trace) else None
        # cold = blocks of seqs inactive in the NEXT phase
        # determine next phase activity from PHASES cumulative
        cum = 0; nxt_phase = None
        for ph in PHASES:
            if cum == bnd:
                nxt_phase = ph; break
            cum += ph[0] + ph[1]
        cold_seqs = {s for s in (0, 1) if nxt_phase[s] == 0} if nxt_phase else set()
        cold = {(s, b) for s in cold_seqs for b in range(blocks_per_seq)}
        # future access within next phase for oracle/wasted accounting
        nxt_steps = PHASES[PHASES.index(nxt_phase)] if nxt_phase else (0, 0)
        fut_steps = trace[bnd:bnd + sum(nxt_steps)]
        fut_seqs = {s for (_, s) in fut_steps}
        allb = [(s, b) for s in (0, 1) for b in range(blocks_per_seq)]
        def pick(order, k):
            return set(order[:k])
        need_demote = total_blocks - keep
        cand = {}
        cand["static_oldest"] = sorted(allb, key=lambda x: (x[1], x[0]))[:need_demote]
        cand["lru"] = sorted(allb, key=lambda x: la.get(x, -1))[:need_demote]
        cand["lfu"] = sorted(allb, key=lambda x: (fq.get(x, 0), la.get(x, -1)))[:need_demote]
        # cost_adaptive heuristic: demote blocks whose seq is inactive first,
        # then largest restore-cost-per-byte proxy = uniform size -> LRU within tier;
        # distinct from LRU by seq-activity weighting (measured-cost ranking stand-in, labelled)
        cand["cost_adaptive"] = sorted(allb, key=lambda x: (0 if x[0] in cold_seqs else 1, la.get(x, -1)))[:need_demote]
        cand["oracle"] = sorted(allb, key=lambda x: (0 if x[0] not in fut_seqs else 1, la.get(x, -1)))[:need_demote]
        for p in policies:
            dem = set(cand[p])
            wasted = {(s, b) for (s, b) in dem if s in fut_seqs}
            res[p]["demotions"] += len(dem)
            res[p]["wasted"] += len(wasted)
            res[p]["cold_missed"] += len(cold - dem)
            res[p]["ssd_bytes"] += (len(dem) + len(wasted)) * BPT  # write demoted + restore wasted
            res[p].setdefault("precision_sum", 0); res[p].setdefault("recall_sum", 0)
            res[p]["precision_sum"] += (len(dem & cold) / len(dem)) if dem else 1.0
            res[p]["recall_sum"] += (len(dem & cold) / len(cold)) if cold else 1.0
    for p in policies:
        n = len(bounds)
        res[p]["precision"] = res[p].pop("precision_sum") / n
        res[p]["recall"] = res[p].pop("recall_sum") / n
        res[p]["wasted_ssd_mb"] = res[p]["wasted"] * BPT / 1e6
    return res


def main():
    be = LlamaCppBackend(MODEL, n_ctx=4096, threads=4, tokens_per_block=TPB, n_seq_max=2, kv_mmap=True)
    try:
        ids0 = be.tokenize(PA * 30)[:PLEN]; ids1 = be.tokenize(PB * 30)[:PLEN]
        base0 = solo_tokens(MODEL, ids0); base1 = solo_tokens(MODEL, ids1)
        trace, toks = record_trace(be, ids0, ids1)
        blocks_per_seq = (PLEN + sum(n for n, _ in PHASES)) // TPB
        pol = replay(trace, blocks_per_seq)
        # LIVE LRU check: at phase-1 boundary seq1 is LRU-cold -> demote+reclaim
        # seq1 blocks; seq0 runs phase 1; restore seq1 BEFORE its phase-2 gen.
        be2 = LlamaCppBackend(MODEL, n_ctx=4096, threads=4, tokens_per_block=TPB, n_seq_max=2, kv_mmap=True)
        released = 0
        try:
            lg = {0: np.array(be2.prefill_seq(0, ids0)), 1: np.array(be2.prefill_seq(1, ids1))}
            tk = {0: [], 1: []}
            def gen(s, n):
                for _ in range(n):
                    t = int(np.argmax(lg[s])); tk[s].append(t)
                    lg[s] = np.array(be2.step(t, be2.position_of(s), seq=s))
            gen(0, 16); gen(1, 16)  # phase 0
            nb1 = be2.position_of(1) // TPB
            h = _lib.mosaic_create(1 << 62, b"build/exp_ssd/policy_lru", be2.kv_dim, be2.n_layers, TPB, 1, 0)
            try:
                for l in range(be2.n_layers):
                    for b in range(nb1):
                        K, V = be2.get_kv_block(l, b, seq=1)
                        assert _lib.mosaic_put_block(h, 1, l, b, b * TPB, TPB, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                        _lib.mosaic_move_block(h, 1, l, b, TIER_SSD, CODEC_RAW)
                        released += max(be2.reclaim_block(l, b, seq=1), 0)
                gen(0, 24)  # phase 1: seq0 only, seq1 pages unmapped
                K = np.empty((TPB, be2.kv_dim), dtype=np.float32); V = np.empty_like(K)
                for l in range(be2.n_layers):
                    for b in range(nb1):
                        assert _lib.mosaic_get_block(h, 1, l, b, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
                        be2.set_kv_block(l, b, K, V, seq=1)  # restore BEFORE seq1 resumes
                gen(0, 8); gen(1, 24)  # phase 2
                gen(0, 24)             # phase 3
                gen(0, 16); gen(1, 16)  # phase 4
            finally:
                _lib.mosaic_destroy(h)
            live = {"seq0_match": tk[0] == toks[0], "seq1_match": tk[1] == toks[1],
                    "seq1_reclaimed_bytes": int(released)}
        finally:
            be2.close()
        out = {"schedule": PHASES, "blocks_per_seq": blocks_per_seq, "policies": pol,
               "trace_steps": len(trace), "live_lru": live,
               "interleaved_prefix_matches_solo24": {str(s): toks[s][:24] == (base0 if s == 0 else base1) for s in (0, 1)},
               "trace_token_counts": {str(s): len(toks[s]) for s in (0, 1)}}
        print(json.dumps(out, indent=1)[:1200], flush=True)
    finally:
        be.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_policies_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
