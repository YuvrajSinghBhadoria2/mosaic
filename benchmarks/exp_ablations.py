"""Ablations (EXPERIMENT_DESIGN §5): block size sweep + budget sweep on the
workload-shift protocol, adaptive vs best-static reference points.
Usage: python3 benchmarks/exp_ablations.py [--repeats 3]
Writes benchmarks/results/ablations_*.{csv,json}. Run alone.
"""
from __future__ import annotations
import csv, json, pathlib, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
sys.path.insert(0, "benchmarks")
from exp_workload_shift import run_once, reference_streams, PARA_A, PARA_B
from mosaic_driver import tokenize, MODEL_135M

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--gen-per-seq", type=int, default=16)
    args = ap.parse_args()
    prompts = [tokenize(MODEL_135M, PARA_A * 2), tokenize(MODEL_135M, PARA_B * 2)]
    refs = reference_streams(MODEL_135M, prompts, args.gen_per_seq)
    trace = [2.0, 2.0, 0.30, 0.30, 0.30, 0.30, 2.0, 2.0]
    rows = []
    # block-size sweep (adaptive + static_ssd)
    for tp in (8, 16, 32, 64):
        for pol in ("adaptive", "static_ssd", "static_int8"):
            for rep in range(args.repeats):
                rec, _ = run_once(pol, prompts, args.gen_per_seq, 8, trace, refs,
                                  tokens_per_block=tp, run_tag=f"abl_bs{tp}_{pol}_{rep}")
                rec.update({"ablation": "block_size", "tokens_per_block": tp, "repeat": rep})
                rows.append(rec)
                print(f"bs={tp} {pol} rep{rep} excl={rec['makespan_excl_prefill_s']:.3f}s match={rec['match0']}+{rec['match1']}")
    # budget sweep (adaptive only): tight fraction via trace override
    for frac in (0.15, 0.30, 0.60, 1.00):
        trace2 = [2.0, 2.0, frac, frac, frac, frac, 2.0, 2.0]
        for rep in range(args.repeats):
            rec, _ = run_once("adaptive", prompts, args.gen_per_seq, 8, trace2, refs,
                              tokens_per_block=16, run_tag=f"abl_bud{frac}_{rep}")
            rec.update({"ablation": "budget", "tight_frac": frac, "repeat": rep})
            rows.append(rec)
            print(f"budget={frac} adaptive rep{rep} excl={rec['makespan_excl_prefill_s']:.3f}s match={rec['match0']}+{rec['match1']}")
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"ablations_{ts}.csv"
    keys = sorted({k for r in rows for k in r})
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows: w.writerow({k: r.get(k) for k in keys})
    summary = {"rows": rows}
    (RESULTS / f"ablations_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
