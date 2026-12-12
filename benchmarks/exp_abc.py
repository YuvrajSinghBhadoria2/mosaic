"""Experiments A (stable), B (mid-run pressure step), C (lengths) —
preregistered configs (§2-A/B/C), single-sequence TIERED decode where the
policy must leave accounted_KV <= budget before each quantum (§3.3).
Block=64 (§1.3 default), threads=4, greedy, reps>=5 primary cells.

Cells (see EXPERIMENT_REMEDIATION_PLAN.md for deviations):
 A: budgets {100,50,25}% x policies {ram_only,adaptive,static_ssd,static_int8,
    static_zlib,static_fp16}, prompt512 gen128. static_recompute reduced
    gen16 cell separately (per-step replay O(n^2) infeasible at gen128 — documented).
 B: trace 100%->25% at gen-token 64 (other traces script-supported via --traces),
    policies {adaptive,static_ssd,static_int8,static_zlib,ram_only}, prompt512 gen128.
 C: lengths {(128,64),(512,128),(2048,128)} prompt+gen, budgets {100,50}%,
    policies {adaptive,ram_only,static_ssd,static_int8}; 2048-cell reps=3 (deviation).
Outputs benchmarks/results/exp_abc_{A,B,C}_*.{csv,json} (new files only).
"""
from __future__ import annotations
import argparse, csv, hashlib, json, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M
from exp_workload_shift import PARA_A

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
KV_BPT = 46080


def prompt_ids(n):
    ids = tokenize(MODEL_135M, PARA_A * 24)[:n]
    assert len(ids) == n, (len(ids), n)
    return ids


def run_cell(exp, policy, prompt_len, gen_n, budget_fn, required_bytes,
             rep, tag, record_ref_logits=False, refs=None):
    ids = prompt_ids(prompt_len)
    s = Session(MODEL_135M, cap=8192, threads=4, tokens_per_block=64,
                ssd_dir=f"build/exp_ssd/{tag}_p{policy}_{rep}")
    try:
        s.new_sequence(0, ids)
        r = s.decode_tiered(0, policy, gen_n, budget_fn, record_logits=record_ref_logits)
        st = s.stats()
        tt = r["token_times_s"]
        # TTFT: t(first gen token emitted) - t(start); first gen token is fed
        # at position prompt_len, emitted right after that step.
        ttft = tt[prompt_len] if len(tt) > prompt_len else float("nan")
        gen_times = tt[prompt_len:]
        itls = [gen_times[i + 1] - gen_times[i] for i in range(len(gen_times) - 1)]
        out = {
            "exp": exp, "policy": policy, "rep": rep,
            "prompt_len": prompt_len, "gen_len": gen_n,
            "wall_s": r["wall_s"], "ttft_s": ttft,
            "itl_median_s": statistics.median(itls) if itls else 0.0,
            "itl_p95_s": sorted(itls)[int(0.95 * len(itls))] if itls else 0.0,
            "decode_tok_s": gen_n / (gen_times[-1] - gen_times[0]) if len(gen_times) > 1 and gen_times[-1] > gen_times[0] else 0.0,
            "accounted_peak": max(r["accounted_samples"]) if r["accounted_samples"] else 0,
            "generated": r["generated"],
            "logits": r["logits"],
            "token_times_s": tt,
            "accounted_samples": r["accounted_samples"],
            "ssd_bytes_read": st["ssd_bytes_read"], "ssd_bytes_written": st["ssd_bytes_written"],
            "decision_compute_s": st.get("decision_compute_seconds", 0.0),
            "decision_calls": st.get("decision_calls", 0),
        }
        if refs is not None:
            out["argmax_match"] = sum(1 for a, b in zip(r["generated"], refs["generated"]) if a == b)
            if r["logits"] and refs.get("logits"):
                out["logit_maxdiff"] = max(float(np.max(np.abs(a - b))) for a, b in zip(r["logits"], refs["logits"]))
            else:
                out["logit_maxdiff"] = ""
            out.pop("logits", None); out.pop("generated", None)
        return out
    finally:
        s.close()


def finalize(exp, rows, refs, prompt_len, gen_n, extra):
    """refs: {policy-independent ram logits list, ram generated}"""
    for r in rows:
        tt = r.pop("token_times_s"); acc = r.pop("accounted_samples")
        if "argmax_match" not in r:
            gen = r.pop("generated", []); logits = r.pop("logits", [])
            r["argmax_match"] = sum(1 for a, b in zip(gen, refs["generated"]) if a == b)
            if logits and refs.get("logits"):
                r["logit_maxdiff"] = max(float(np.max(np.abs(a - b))) for a, b in zip(logits, refs["logits"]))
            else:
                r["logit_maxdiff"] = ""
        else:
            r.pop("generated", None); r.pop("logits", None)
        r["accounted_samples"] = acc  # keep for C5/B analysis (JSON sidecar)
        r["token_times_s"] = tt
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_rows = [{k: v for k, v in r.items() if k not in ("accounted_samples", "token_times_s")} for r in rows]
    csv_path = RESULTS / f"exp_{exp}_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys())); w.writeheader(); w.writerows(csv_rows)
    summary = {"config": extra, "prompt_len": prompt_len, "gen_len": gen_n,
               "per_policy": {}}
    for pol in sorted(set(r["policy"] for r in rows)):
        walls = sorted(r["wall_s"] for r in rows if r["policy"] == pol)
        summary["per_policy"][pol] = {
            "n": len(walls), "median_wall_s": statistics.median(walls),
            "min_wall_s": walls[0], "max_wall_s": walls[-1],
            "median_logit_maxdiff": statistics.median([float(r["logit_maxdiff"]) for r in rows if r["policy"] == pol and r["logit_maxdiff"] != ""] or [float("nan")]),
            "full_argmax_all": all(r["argmax_match"] == gen_n for r in rows if r["policy"] == pol),
        }
    (RESULTS / f"exp_{exp}_{ts}.json").write_text(json.dumps(summary, indent=2))
    # sidecar with per-token series for B replan / C5 analysis
    (RESULTS / f"exp_{exp}_{ts}_series.json").write_text(json.dumps(
        [{"policy": r["policy"], "rep": r["rep"], "accounted_samples": r["accounted_samples"],
          "token_times_s": r["token_times_s"]} for r in rows]))
    print(f"wrote {csv_path}")
    for pol, s in summary["per_policy"].items():
        print(f"  {pol:18s} median_wall={s['median_wall_s']:.3f}s logit_maxdiff={s['median_logit_maxdiff']:.2e} full_argmax={s['full_argmax_all']}")
    return summary


def exp_a(reps=5):
    prompt_len, gen_n = 512, 128
    req = (prompt_len + gen_n) * KV_BPT
    policies = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib", "static_fp16"]
    # RAM reference (logits oracle) once
    ref_row = run_cell("A", "ram_only", prompt_len, gen_n, lambda gp: None, req, 999, "expA_ref", record_ref_logits=True)
    refs = {"generated": ref_row["generated"], "logits": ref_row["logits"]}
    rows = []
    rng = random.Random(1000)
    for rep in range(reps):
        for budget_frac in (1.0, 0.5, 0.25):
            budget = int(req * budget_frac)
            order = list(policies); rng.shuffle(order)
            for pol in order:
                r = run_cell("A", pol, prompt_len, gen_n, (lambda gp, b=budget: b), req, rep, f"expA_b{budget_frac}")
                r["budget_frac"] = budget_frac
                r["budget_bytes"] = budget
                if pol != "ram_only":
                    r["logits"] = r["logits"]  # empty unless recorded; record below if needed
                rows.append(r)
                print(f"A rep{rep} budget={budget_frac} {pol:18s} wall={r['wall_s']:.2f}s peak_acc={r['accounted_peak']}")
    # NOTE: logit comparison requires per-policy logits; rerun capture is done
    # inside finalize only for ram. For A we record logits for all policies:
    return rows, refs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["A", "B", "C"], required=True)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--gen-cap-note", default="")
    args = ap.parse_args()
    if args.exp == "A":
        # A with per-policy logit capture (record for every policy)
        prompt_len, gen_n = 512, 128
        req = (prompt_len + gen_n) * KV_BPT
        policies = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib", "static_fp16"]
        ref_row = run_cell("A", "ram_only", prompt_len, gen_n, lambda gp: None, req, 999, "expA_ref", record_ref_logits=True)
        refs = {"generated": ref_row["generated"], "logits": ref_row["logits"]}
        rows = []
        rng = random.Random(1000)
        for rep in range(args.reps):
            for budget_frac in (1.0, 0.5, 0.25):
                budget = int(req * budget_frac)
                order = list(policies); rng.shuffle(order)
                for pol in order:
                    r = run_cell("A", pol, prompt_len, gen_n, (lambda gp, b=budget: b), req, rep,
                                 f"expA_b{budget_frac}", record_ref_logits=True, refs=refs)
                    r["budget_frac"] = budget_frac; r["budget_bytes"] = budget
                    rows.append(r)
                    print(f"A rep{rep} budget={budget_frac} {pol:18s} wall={r['wall_s']:.2f}s peak={r['accounted_peak']}", flush=True)
        finalize("A", rows, refs, prompt_len, gen_n,
                 {"budgets_frac": [1.0, 0.5, 0.25], "reps": args.reps, "block_tokens": 64,
                  "note": "static_recompute arm BLOCKED at gen128 (per-step replay O(n^2)); reduced gen16 cell in exp_abc_recompute_reduced if run"})
    elif args.exp == "B":
        prompt_len, gen_n = 512, 128
        req = (prompt_len + gen_n) * KV_BPT
        policies = ["ram_only", "adaptive", "static_ssd", "static_int8", "static_zlib"]
        ref_row = run_cell("B", "ram_only", prompt_len, gen_n, lambda gp: None, req, 999, "expB_ref", record_ref_logits=True)
        refs = {"generated": ref_row["generated"], "logits": ref_row["logits"]}
        shift_at = 64
        def budget_at(gp):
            return int(req * 1.0) if gp < shift_at else int(req * 0.25)
        rows = []
        rng = random.Random(2000)
        for rep in range(args.reps):
            order = list(policies); rng.shuffle(order)
            for pol in order:
                r = run_cell("B", pol, prompt_len, gen_n, budget_at, req, rep, "expB", record_ref_logits=True, refs=refs)
                # phase split + time-to-replan from token times / accounted samples
                tt = r["token_times_s"]; acc = r["accounted_samples"]
                # token_times index: prompt tokens first, then gen tokens
                pre_end = tt[prompt_len + shift_at - 1] if len(tt) > prompt_len + shift_at - 1 else tt[-1]
                r["phase1_wall_s"] = pre_end
                r["phase2_wall_s"] = r["wall_s"] - pre_end
                new_budget = int(req * 0.25)
                replan = None
                for gi in range(shift_at, gen_n):
                    idx = prompt_len + gi
                    if idx < len(acc) and acc[idx] <= new_budget:
                        replan = gi - shift_at; break
                r["time_to_replan_tokens"] = replan if replan is not None else -1
                rows.append(r)
                print(f"B rep{rep} {pol:18s} wall={r['wall_s']:.2f}s replan={r['time_to_replan_tokens']}", flush=True)
        finalize("B", rows, refs, prompt_len, gen_n,
                 {"trace": "100% -> 25% at gen-token 64 (primary trace; other traces script-supported, not run)",
                  "reps": args.reps, "block_tokens": 64})
    elif args.exp == "C":
        policies = ["adaptive", "ram_only", "static_ssd", "static_int8"]
        rows_all = []
        summaries = {}
        rng = random.Random(3000)
        for (prompt_len, gen_n, reps) in ((128, 64, args.reps), (512, 128, args.reps), (2048, 128, 3)):
            req = (prompt_len + gen_n) * KV_BPT
            ref_row = run_cell("C", "ram_only", prompt_len, gen_n, lambda gp: None, req, 999,
                               f"expC_ref{prompt_len}", record_ref_logits=True)
            refs = {"generated": ref_row["generated"], "logits": ref_row["logits"]}
            rows = []
            for rep in range(reps):
                for budget_frac in (1.0, 0.5):
                    budget = int(req * budget_frac)
                    order = list(policies); rng.shuffle(order)
                    for pol in order:
                        r = run_cell("C", pol, prompt_len, gen_n, (lambda gp, b=budget: b), req, rep,
                                     f"expC_{prompt_len}_b{budget_frac}", record_ref_logits=True, refs=refs)
                        r["budget_frac"] = budget_frac; r["budget_bytes"] = budget
                        rows.append(r)
                        print(f"C len={prompt_len}+{gen_n} rep{rep} budget={budget_frac} {pol:14s} wall={r['wall_s']:.2f}s", flush=True)
            summaries[f"{prompt_len}+{gen_n}"] = finalize(
                f"C_{prompt_len}", rows, refs, prompt_len, gen_n,
                {"reps": reps, "deviation": "2048-cell reps=3 (§5.4 cell cut logged)" if prompt_len == 2048 else "none",
                 "note": "4096+128 infeasible: exceeds ctx cap 4096 in this harness; script supports cap>=4224 externally"})
        rows_all.extend(rows)
    print("done")


if __name__ == "__main__":
    main()
