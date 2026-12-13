"""Exp D (standalone subset) — block sizes x budgets, tiered decode.
Preregistered levels {16,32,64,128,256} x {50,25}% x {adaptive, static-SSD,
static-recompute}. Executed subset (documented cuts per design §5.4):
blocks {16,64,256}, budgets {50,25}%, policies {adaptive, static_ssd}, reps 5.
Static-recompute arm infeasible at len 1152 (per-step replay O(n^2)) —
script supports it via --policies static_recompute at reduced gen if desired;
not run here. Prompt 1024 tok, gen 128 (design levels).
Outputs benchmarks/results/exp_d_*.{csv,json} (new files on v1.1 branch)."""
from __future__ import annotations
import argparse, csv, json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M
from exp_workload_shift import PARA_A

RESULTS = pathlib.Path("benchmarks/results")
KV_BPT = 46080


def run_once(tpb, budget_frac, policy, rep, prompt_len=1024, gen_n=128):
    ids = tokenize(MODEL_135M, PARA_A * 24)[:prompt_len]
    req = (prompt_len + gen_n) * KV_BPT
    budget = int(req * budget_frac)
    s = Session(MODEL_135M, cap=8192, threads=4, tokens_per_block=tpb,
                ssd_dir=f"build/exp_ssd/expD_b{tpb}_{policy}_{rep}")
    try:
        s.new_sequence(0, ids)
        r = s.decode_tiered(0, policy, gen_n, lambda gp: budget)
        st = s.stats()
        return {"tokens_per_block": tpb, "budget_frac": budget_frac, "budget_bytes": budget,
                "policy": policy, "rep": rep, "wall_s": r["wall_s"],
                "accounted_peak": max(r["accounted_samples"]) if r["accounted_samples"] else 0,
                "ssd_bytes_read": st["ssd_bytes_read"], "ssd_bytes_written": st["ssd_bytes_written"],
                "generated": r["generated"]}
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--blocks", default="16,64,256")
    ap.add_argument("--policies", default="adaptive,static_ssd")
    args = ap.parse_args()
    # RAM reference generated stream (one run) for correctness reporting
    ref = run_once(64, 1.0, "ram_only", 999)
    ref_gen = ref.pop("generated")
    rows = []
    for tpb in [int(x) for x in args.blocks.split(",")]:
        for bf in (0.5, 0.25):
            for pol in [p.strip() for p in args.policies.split(",")]:
                for rep in range(args.reps):
                    r = run_once(tpb, bf, pol, rep)
                    gen = r.pop("generated")
                    r["argmax_match"] = sum(1 for a, b in zip(gen, ref_gen) if a == b)
                    rows.append(r)
                    print(f"D bs={tpb} budget={bf} {pol} rep{rep} wall={r['wall_s']:.1f}s match={r['argmax_match']}/128", flush=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"exp_d_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    summary = {"config": {"blocks": args.blocks, "policies": args.policies, "reps": args.reps,
                          "prompt_len": 1024, "gen_len": 128,
                          "deviations": "subset blocks {16,64,256} of {16,32,64,128,256}; recompute arm not run (O(n^2) infeasible at len1152); see FINAL_PROJECT_STATE"},
               "rows": rows, "ram_reference_generated": ref_gen}
    (RESULTS / f"exp_d_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
