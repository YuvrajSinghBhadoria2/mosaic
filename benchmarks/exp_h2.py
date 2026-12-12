"""Exp H expansion at preregistered scale (§7.2): 2 seqs, prompt ~1024 tok
(PARA x8 actual counts logged), gen 128, quantum 16, block 64.
Traces: constant-low 35% (primary new), high->low->high shift (design §7.2:
quanta 1-4 100%, 5-6 35%, 7-8 100% per seq -> switch-indexed here),
constant-high 100% (optional flag; adaptive~RAM by construction at ample).
Policies: adaptive, static_ssd, static_int8, ram_only (zlib/fp16/recompute
covered at previous scale; recompute arm infeasible here — documented).
Reps 5. Reuses exp_workload_shift.run_once harness verbatim.
Outputs benchmarks/results/exp_h2_{trace}_*.{csv,json} via run_once summaries.
"""
from __future__ import annotations
import argparse, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from exp_workload_shift import run_once, reference_streams, PARA_A, PARA_B
from mosaic_driver import tokenize, MODEL_135M

RESULTS = pathlib.Path("benchmarks/results")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace", choices=["low", "shift", "high"], required=True)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--policies", default="adaptive,static_ssd,static_int8,ram_only")
    args = ap.parse_args()
    prompts = [tokenize(MODEL_135M, PARA_A * 8), tokenize(MODEL_135M, PARA_B * 8)]
    print(f"prompt token counts: {[len(p) for p in prompts]}")
    gen_n, quantum = 128, 16
    n_switches = 2 * (gen_n // quantum)
    if args.trace == "low":
        trace = [0.35] * (n_switches + 2)
    elif args.trace == "high":
        trace = [1.0] * (n_switches + 2)
    else:  # shift per §7.2: per-seq quanta 1-4 high, 5-6 low, 7-8 high
        trace = []
        # switch k (0-based) leaves seq after quantum number floor(k/2)+1 of that seq
        for k in range(n_switches + 2):
            q = k // 2 + 1
            trace.append(0.35 if q in (5, 6) else 1.0)
    print(f"trace ({args.trace}): {trace}")
    refs = reference_streams(MODEL_135M, prompts, gen_n)
    print(f"references computed: {refs}")
    policies = [p.strip() for p in args.policies.split(",")]
    import random
    rng = random.Random(5000)
    rows = []
    for rep in range(args.reps):
        order = list(policies); rng.shuffle(order)
        for pol in order:
            tag = f"exp_h2_{args.trace}_{pol}_{rep}"
            rec, dlog = run_once(pol, prompts, gen_n, quantum, trace, refs,
                                 tokens_per_block=64, run_tag=tag)
            rec["repeat"] = rep
            rec["trace"] = args.trace
            rows.append(rec)
            print(f"rep{rep} {args.trace} {pol:14s} excl={rec['makespan_excl_prefill_s']:.3f}s "
                  f"match={rec['match0']}+{rec['match1']}/{2*gen_n} ssd_r={rec['ssd_bytes_read']/1e6:.1f}MB", flush=True)
            (RESULTS / f"exp_h2_{args.trace}_{pol}_{rep}_decisions.csv").write_text(dlog)
    summary = {"trace": args.trace, "budget_trace": trace,
               "prompt_tokens": [len(p) for p in prompts], "gen_per_seq": gen_n,
               "quantum": quantum, "block_tokens": 64, "reps": args.reps,
               "per_policy": {}}
    for pol in policies:
        ms = sorted(r["makespan_excl_prefill_s"] for r in rows if r["policy"] == pol)
        summary["per_policy"][pol] = {
            "n": len(ms), "median_makespan_excl_prefill_s": statistics.median(ms),
            "min": ms[0], "max": ms[-1],
            "all_match_full": all(r["match0"] == gen_n and r["match1"] == gen_n for r in rows if r["policy"] == pol)}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (RESULTS / f"exp_h2_{args.trace}_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary["per_policy"], indent=1))


if __name__ == "__main__":
    main()
