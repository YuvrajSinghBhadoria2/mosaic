"""Phase 1 baseline verification (run from repo root):
1. Numpy oracle vs native Fwd: argmax agreement over N greedy steps (135M).
2. MOSAIC switch round-trip: decode K tokens, switch away (each lossless
   policy), switch back, continue — token stream must match RAM-only exactly.
3. Lossy policies: report argmax agreement (honest degradation, not hidden).

Usage: python3 benchmarks/baseline_check.py [--n 16] [--prompt "..."]
"""
from __future__ import annotations
import argparse, json, sys, time
sys.path.insert(0, "vendor/torchless")
sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import Session, tokenize, POLICIES


def oracle_vs_native(model_path, prompt_ids, n):
    from model import Model
    from kernels.q8lib import Fwd, set_threads
    m = Model(model_path, lazy=False)
    mf = Model(model_path, lazy=True)
    set_threads(4)
    fwd = Fwd(mf, cap=2048)
    m.reset_cache()
    logits_np = m.forward(list(prompt_ids), use_cache=True)
    fwd.reset()
    for p, t in enumerate(prompt_ids):
        fwd.step(int(t), p)
    logits_c = fwd.logits().copy()
    agree = 0
    maxdiff = float(np.max(np.abs(logits_np - logits_c)))
    pos = len(prompt_ids)
    for i in range(n):
        a_np = int(np.argmax(logits_np)); a_c = int(np.argmax(logits_c))
        if a_np == a_c:
            agree += 1
        # teacher-force both with the C token, advance one position
        logits_np = m.forward([a_c], use_cache=True)
        fwd.step(a_c, pos)
        pos += 1
        logits_c = fwd.logits().copy()
    return agree, n, maxdiff


def ram_only_stream(sess_args, prompt_ids, n):
    s = Session(**sess_args)
    try:
        s.new_sequence(0, prompt_ids)
        s.prefill(0)
        out = []
        for _ in range(n):
            tok, _dt = s.step_generated(0)
            out.append(tok)
        return out
    finally:
        s.close()


def switched_stream(sess_args, prompt_ids, n_gen, policy, switch_after):
    """Decode switch_after tokens on seq0, switch to seq1 (short prompt),
    decode 4 there, switch back to seq0 via policy placement, finish."""
    s = Session(**sess_args)
    try:
        other = tokenize(sess_args.get("model_path", __import__("mosaic_driver").MODEL_135M),
                         "The ocean is wide and deep.")
        s.new_sequence(0, prompt_ids)
        s.new_sequence(1, other)
        s.prefill(0)
        out = []
        for _ in range(switch_after):
            tok, _ = s.step_generated(0)
            out.append(tok)
        s.switch_to(1, policy)
        s.prefill(1)
        for _ in range(4):
            s.step_generated(1)
        s.switch_to(0, policy)
        for _ in range(n_gen - switch_after):
            tok, _ = s.step_generated(0)
            out.append(tok)
        return out, s.stats(), s.switch_log
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=16)
    ap.add_argument("--prompt", default="The capital of France is")
    ap.add_argument("--skip-oracle", action="store_true")
    args = ap.parse_args()
    ids = tokenize(__import__("mosaic_driver").MODEL_135M, args.prompt)
    print(f"prompt tokens ({len(ids)}): {ids}")
    if not args.skip_oracle:
        agree, n, md = oracle_vs_native(__import__("mosaic_driver").MODEL_135M, ids, args.n)
        print(f"oracle-vs-native argmax agreement: {agree}/{n}, first-step logit maxdiff={md:.6f}")
    sess_args = dict(cap=2048, threads=4, tokens_per_block=16)
    t0 = time.perf_counter()
    ref = ram_only_stream(sess_args, ids, args.n)
    print(f"RAM-only stream ({args.n}): {ref} in {time.perf_counter()-t0:.2f}s")
    for policy in POLICIES:
        out, stats, slog = switched_stream(sess_args, ids, args.n, policy, switch_after=max(2, args.n // 2))
        match = sum(1 for a, b in zip(out, ref) if a == b)
        print(f"{policy:18s} match {match}/{args.n} switches={[(round(r.get('snapshot_s',0),3), round(r.get('restore_s',0),3)) for r in slog]}")
        print(f"   stats: ram={stats['ram_used']} ssd={stats['ssd_used']} ssd_r={stats['ssd_bytes_read']} ssd_w={stats['ssd_bytes_written']} recomp_toks={stats['recompute_tokens']}")


if __name__ == "__main__":
    main()
