"""Key experiment H: workload shift during continuous inference.

Protocol (per EXPERIMENT_DESIGN.md §7, scaled to measured-feasible sizes):
- 2 sequences, long prompts (repeated paragraph → ~384 tokens), interleaved
  decode in quanta of Q tokens, switching between pre-created contexts via
  KV snapshot/restore through MOSAIC tiers (identical harness all policies).
- Budget trace: phase 1 ample (2x total KV) for first 2 quanta, phase 2 tight
  (~30% of total KV) for middle quanta, phase 3 ample again. Adaptive policy
  receives the budget via set_budget at phase changes; static policies place
  all dormant blocks in their tier regardless (RAM footprint reported).
- Correctness: generated stream per seq compared to RAM-only reference
  (independent full decode per seq). Lossless must be token-exact.
- Repeats: --repeats (default 5). Order randomised per repeat block.
  Results: benchmarks/results/workload_shift_*.csv + .json (raw, per run).

Usage: python3 benchmarks/exp_workload_shift.py [--repeats 5] [--gen-per-seq 32]
       [--quantum 8] [--prompt-repeat 24] [--policies adaptive,static_ssd,...]
       [--tokens-per-block 16] [--prefix TAG]
"""
from __future__ import annotations
import argparse, csv, hashlib, json, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
from mosaic_driver import Session, tokenize, MODEL_135M, POLICIES

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
PARA_A = ("The history of the railway began in the early nineteenth century "
          "when steam locomotives first carried passengers between industrial towns. ")
PARA_B = ("Photosynthesis is the process by which green plants convert sunlight, "
          "water, and carbon dioxide into oxygen and glucose. ")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def reference_streams(model_path, prompts, gen_per_seq, threads=4):
    refs = {}
    for seq, ids in enumerate(prompts):
        s = Session(model_path=model_path, cap=4096, threads=threads)
        try:
            s.new_sequence(seq, ids); s.prefill(seq)
            out = []
            for _ in range(gen_per_seq):
                tok, _ = s.step_generated(seq); out.append(tok)
            refs[seq] = out
        finally:
            s.close()
    return refs


def run_once(policy, prompts, gen_per_seq, quantum, budget_trace, refs,
             tokens_per_block=16, run_tag="x", allow_lossy=False):
    total_kv = sum(len(p) + gen_per_seq for p in prompts) * 30 * 192 * 2 * 4
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=tokens_per_block,
                ssd_dir=f"build/exp_ssd/{run_tag}", allow_lossy=allow_lossy)
    step_times = []
    try:
        for seq, ids in enumerate(prompts):
            s.new_sequence(seq, ids)
        s.prefill(0)
        prefilled = {0}
        prefill_other_s = [0.0]
        generated = {0: [], 1: []}
        remaining = {0: gen_per_seq, 1: gen_per_seq}
        cur = 0
        t_start = time.perf_counter()
        switch_idx = 0
        other = 1
        phase = 0
        while remaining[0] > 0 or remaining[1] > 0:
            # budget phase by switches so far: ample, tight, ample
            frac = budget_trace[switch_idx] if switch_idx < len(budget_trace) else budget_trace[-1]
            s.set_budget(int(total_kv * frac))
            if remaining[cur] > 0:
                for _ in range(min(quantum, remaining[cur])):
                    tok, dt = s.step_generated(cur)
                    generated[cur].append(tok)
                    step_times.append(dt)
                    remaining[cur] -= 1
            if remaining[other] > 0:
                s.switch_to(other, "adaptive" if policy == "adaptive" else policy)
                if other not in prefilled:
                    _pt0 = time.perf_counter()
                    s.prefill(other)
                    prefill_other_s[0] += time.perf_counter() - _pt0
                    prefilled.add(other)
                switch_idx += 1
                cur, other = other, cur
            else:
                break
        makespan = time.perf_counter() - t_start
        makespan_excl_prefill = makespan - prefill_other_s[0]
        st = s.stats()
        match = {seq: sum(1 for a, b in zip(generated[seq], refs[seq]) if a == b) for seq in (0, 1)}
        sw = s.switch_log
        rec = {
            "policy": policy, "run_tag": run_tag, "makespan_s": makespan,
            "makespan_excl_prefill_s": makespan_excl_prefill, "prefill_other_s": prefill_other_s[0],
            "decode_s_sum": sum(step_times), "n_steps": len(step_times),
            "median_step_s": statistics.median(step_times) if step_times else 0.0,
            "switch_snapshot_s": sum(r.get("snapshot_s", 0.0) for r in sw),
            "switch_place_s": sum(r.get("place_s", 0.0) for r in sw),
            "switch_restore_s": sum(r.get("restore_s", 0.0) for r in sw),
            "n_switches": len(sw),
            "ram_used": st["ram_used"], "ssd_bytes_read": st["ssd_bytes_read"],
            "ssd_bytes_written": st["ssd_bytes_written"],
            "recompute_tokens": st["recompute_tokens"], "recompute_ops": st["recompute_ops"],
            "match0": match[0], "match1": match[1], "gen_per_seq": gen_per_seq,
            "replay_passes": s.replay_passes, "replay_tokens": s.replay_tokens,
            "replay_seconds": s.replay_seconds,
            "decisions": st.get(" decisions", 0),
        }
        return rec, s.decision_log()
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--gen-per-seq", type=int, default=32)
    ap.add_argument("--quantum", type=int, default=8)
    ap.add_argument("--prompt-repeat", type=int, default=24)
    ap.add_argument("--policies", default=",".join(POLICIES))
    ap.add_argument("--tokens-per-block", type=int, default=16)
    ap.add_argument("--prefix", default="workload_shift")
    ap.add_argument("--allow-lossy", action="store_true",
                    help="adaptive may use fp16/int8 tiers (separate claim C7)")
    args = ap.parse_args()
    policies = [p.strip() for p in args.policies.split(",") if p.strip()]
    prompts = [tokenize(MODEL_135M, PARA_A * args.prompt_repeat),
               tokenize(MODEL_135M, PARA_B * args.prompt_repeat)]
    print(f"prompt token counts: {[len(p) for p in prompts]}")
    total_kv = sum(len(p) + args.gen_per_seq for p in prompts) * 30 * 192 * 2 * 4
    print(f"total KV fp32 both seqs: {total_kv/1e6:.1f} MB; model sha256={sha(MODEL_135M)[:16]}...")
    print("computing RAM-only reference streams...")
    t0 = time.perf_counter()
    refs = reference_streams(MODEL_135M, prompts, args.gen_per_seq)
    print(f"references in {time.perf_counter()-t0:.1f}s: {refs}")
    budget_trace = [2.0, 2.0, 0.30, 0.30, 0.30, 0.30, 2.0, 2.0]
    rows = []
    rng = random.Random(12345)
    for rep in range(args.repeats):
        order = list(policies); rng.shuffle(order)
        for pol in order:
            tag = f"{args.prefix}_{pol}_{rep}"
            rec, dlog = run_once(pol, prompts, args.gen_per_seq, args.quantum,
                                 budget_trace, refs, args.tokens_per_block, tag,
                                 allow_lossy=args.allow_lossy)
            rec["repeat"] = rep
            rows.append(rec)
            print(f"rep{rep} {pol:18s} makespan={rec['makespan_s']:.3f}s match={rec['match0']}+{rec['match1']}/{2*args.gen_per_seq} "
                  f"sw(snap/place/rest)={rec['switch_snapshot_s']:.3f}/{rec['switch_place_s']:.3f}/{rec['switch_restore_s']:.3f} "
                  f"ssd_r={rec['ssd_bytes_read']/1e6:.2f}MB recomp_tok={rec['recompute_tokens']}")
            (RESULTS / f"{args.prefix}_{pol}_{rep}_decisions.csv").write_text(dlog)
    # write raw CSV + summary JSON
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"{args.prefix}_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    summary = {"config": vars(args), "prompt_tokens": [len(p) for p in prompts],
               "total_kv_bytes": total_kv, "budget_trace": budget_trace,
               "model_sha256": sha(MODEL_135M), "refs": {str(k): v for k, v in refs.items()},
               "per_policy": {}}
    for pol in policies:
        ms = sorted(r["makespan_excl_prefill_s"] for r in rows if r["policy"] == pol)
        summary["per_policy"][pol] = {
            "n": len(ms), "median_makespan_s": statistics.median(ms),
            "min_makespan_s": ms[0], "max_makespan_s": ms[-1],
            "all_match_full": all(r["match0"] == args.gen_per_seq and r["match1"] == args.gen_per_seq
                                  for r in rows if r["policy"] == pol)}
    json_path = RESULTS / f"{args.prefix}_{ts}.json"
    json_path.write_text(json.dumps(summary, indent=2))
    print(f"\nwrote {csv_path} and {json_path}")
    for pol, s in summary["per_policy"].items():
        print(f"{pol:18s} median={s['median_makespan_s']:.3f}s range=[{s['min_makespan_s']:.3f},{s['max_makespan_s']:.3f}] full_match={s['all_match_full']}")
    if "adaptive" in summary["per_policy"]:
        ad = summary["per_policy"]["adaptive"]["median_makespan_s"]
        statics = {p: s["median_makespan_s"] for p, s in summary["per_policy"].items() if p != "adaptive"}
        best = min(statics, key=statics.get)
        print(f"C1 check: adaptive/best-static({best}) = {ad/statics[best]:.3f} (PASS needs <=0.90)")


if __name__ == "__main__":
    main()
