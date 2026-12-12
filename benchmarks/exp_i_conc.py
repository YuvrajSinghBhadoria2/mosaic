"""Exp I — concurrent requests, in-process time-sliced (§2-I honesty note).

Contexts N in {1,2,4} in ONE process, token-quantum (8) round-robin through
the shared MOSAIC manager; total threads still 4. This measures switching/
accounting under a shared budget — NOT true parallel decode throughput.
Per-seq prompt 512 + gen 64. Shared budget {100%, 50%} of combined required.
Policies {adaptive, static_ssd} + ram_only reference (inflation baseline).
Reps 5. C10: adaptive makespan <=1.00x best static at N=2 tight + C5 holds.
Outputs benchmarks/results/exp_i_*.{csv,json} (new).
"""
from __future__ import annotations
import csv, json, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
from mosaic_driver import Session, tokenize, MODEL_135M
from exp_workload_shift import PARA_A, PARA_B
from exp_abc import prompt_ids

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
KV_BPT = 46080
PARAS = [PARA_A, PARA_B, PARA_A[::-1], PARA_B[::-1]]


def run_once(n_ctx, budget_frac, policy, rep, gen_n=64, quantum=8):
    prompt_len = 512
    req_total = n_ctx * (prompt_len + gen_n) * KV_BPT
    budget = int(req_total * budget_frac)
    s = Session(MODEL_135M, cap=8192, threads=4, tokens_per_block=64,
                ssd_dir=f"build/exp_ssd/expI_n{n_ctx}_{policy}_{rep}",
                ram_budget_bytes=budget if policy == "adaptive" else 1 << 62)
    try:
        prompts = []
        for c in range(n_ctx):
            ids = tokenize(MODEL_135M, PARAS[c % len(PARAS)] * 24)[:prompt_len]
            prompts.append(ids)
            s.new_sequence(c, ids)
        # prefill all contexts sequentially (startup excluded from makespan below)
        t_prefill0 = time.perf_counter()
        for c in range(n_ctx):
            s.switch_to(c, "ram_only")  # restore len-0 (no-op) then prefill
            s.prefill(c)
            # Cache each seq's next-token now: ctx logits are NOT restorable
            # after a switch, so step_generated must not read stale logits.
            import numpy as _np
            s.seqs[c]["pending"] = int(_np.argmax(s.fwd.logits()))
        prefill_s = time.perf_counter() - t_prefill0
        generated = {c: [] for c in range(n_ctx)}
        remaining = {c: gen_n for c in range(n_ctx)}
        cur = 0
        # ensure ctx holds seq0 state (fix 2026-12-12: skip restore when seq0
        # is already active in ctx and was never snapshotted — root cause of
        # the first Exp I crash: restore get failed seq=0 blk=0)
        if s.active != 0:
            s.switch_to(0, "ram_only")
        t0 = time.perf_counter()
        peak_acc = 0
        while any(v > 0 for v in remaining.values()):
            if remaining[cur] == 0:
                cur = (cur + 1) % n_ctx
                continue
            for _ in range(min(quantum, remaining[cur])):
                tok, _dt = s.step_generated(cur)
                generated[cur].append(tok)
                remaining[cur] -= 1
            nxt = next((c for c in range(n_ctx) if remaining[c] > 0 and c != cur), None)
            if nxt is None:
                continue  # only cur remains unfinished: keep decoding it (fix 2026-12-12; previous run truncated final quanta)
            if policy == "adaptive":
                s.set_budget(budget)
            s.switch_to(nxt, policy)
            peak_acc = max(peak_acc, int(__import__("mosaic_driver")._lib.mosaic_ram_used(s.h)))
            cur = nxt
        makespan = time.perf_counter() - t0
        st = s.stats()
        return {"n_ctx": n_ctx, "budget_frac": budget_frac, "policy": policy, "rep": rep,
                "makespan_s": makespan, "prefill_all_s": prefill_s,
                "gen_per_seq": generated, "peak_accounted_after_switch": peak_acc,
                "ssd_bytes_read": st["ssd_bytes_read"], "ssd_bytes_written": st["ssd_bytes_written"]}
    finally:
        s.close()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    args = ap.parse_args()
    # RAM references per N (full independent decode per seq, for match + inflation base)
    rows = []
    rng = random.Random(4000)
    for rep in range(args.reps):
        for n_ctx in (1, 2, 4):
            for budget_frac in (1.0, 0.5):
                order = ["adaptive", "static_ssd", "ram_only"]
                rng.shuffle(order)
                for pol in order:
                    if pol == "ram_only" and budget_frac != 1.0:
                        continue  # ram reference once per (N,rep) at ample accounting
                    r = run_once(n_ctx, budget_frac, pol, rep)
                    r["gen_counts"] = {str(k): len(v) for k, v in r.pop("gen_per_seq").items()}
                    rows.append(r)
                    print(f"I N={n_ctx} budget={budget_frac} {pol:12s} rep{rep} makespan={r['makespan_s']:.2f}s", flush=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"exp_i_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    summary = {"per_cell": {}}
    for n_ctx in (1, 2, 4):
        for bf in (1.0, 0.5):
            for pol in ("adaptive", "static_ssd", "ram_only"):
                vals = sorted(r["makespan_s"] for r in rows if r["n_ctx"] == n_ctx and r["budget_frac"] == bf and r["policy"] == pol)
                if vals:
                    summary["per_cell"][f"N{n_ctx}_b{bf}_{pol}"] = {"n": len(vals), "median_makespan_s": statistics.median(vals)}
    (RESULTS / f"exp_i_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {csv_path}")
    for k, v in summary["per_cell"].items():
        print(f"  {k}: {v['median_makespan_s']:.3f}s (n={v['n']})")


if __name__ == "__main__":
    main()
