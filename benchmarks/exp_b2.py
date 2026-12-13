"""Exp B secondary traces (25->100% @gen64, 50->15% @gen64) — completes the
preregistered B trace set (primary 100->25% already run as exp_B).
Reuses exp_abc.run_cell (block64, prompt512, gen128, reps5, logit scoring)."""
from __future__ import annotations
import sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from exp_abc import run_cell, finalize

KV_BPT = 46080


def main():
    prompt_len, gen_n = 512, 128
    req = (prompt_len + gen_n) * KV_BPT
    policies = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
    ref_row = run_cell("B2", "ram_only", prompt_len, gen_n, lambda gp: None, req, 999, "expB2_ref", record_ref_logits=True)
    refs = {"generated": ref_row["generated"], "logits": ref_row["logits"]}
    all_rows = []
    for trace_name, (f1, f2) in {"25to100": (0.25, 1.0), "50to15": (0.50, 0.15)}.items():
        def budget_at(gp, f1=f1, f2=f2):
            return int(req * (f1 if gp < 64 else f2))
        rows = []
        import random
        rng = random.Random(6000)
        for rep in range(5):
            order = list(policies); rng.shuffle(order)
            for pol in order:
                r = run_cell("B2", pol, prompt_len, gen_n, budget_at, req, rep,
                             f"expB2_{trace_name}", record_ref_logits=True, refs=refs)
                tt = r["token_times_s"]; acc = r["accounted_samples"]
                pre_end = tt[prompt_len + 63] if len(tt) > prompt_len + 63 else tt[-1]
                r["phase1_wall_s"] = pre_end
                r["phase2_wall_s"] = r["wall_s"] - pre_end
                nb = int(req * f2)
                replan = -1
                for gi in range(64, gen_n):
                    idx = prompt_len + gi
                    if idx < len(acc) and acc[idx] <= nb:
                        replan = gi - 64; break
                r["time_to_replan_tokens"] = replan
                r["trace"] = trace_name
                rows.append(r)
                print(f"B2 {trace_name} rep{rep} {pol:18s} wall={r['wall_s']:.2f}s replan={replan}", flush=True)
        all_rows.extend(rows)
        finalize(f"B2_{trace_name}", rows, refs, prompt_len, gen_n,
                 {"trace": f"{int(f1*100)}% -> {int(f2*100)}% at gen-token 64 (secondary B traces)", "reps": 5, "block_tokens": 64})
    print("done")


if __name__ == "__main__":
    main()
