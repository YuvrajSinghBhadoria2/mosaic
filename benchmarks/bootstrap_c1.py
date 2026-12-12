"""Preregistered C1 bootstrap CI (EXPERIMENT_DESIGN §5.2).

Method (documented pre-analysis choices):
- Input: paired repeat-block observations from existing raw CSVs (read-only;
  no result file is modified). Repeat blocks contain all policies (§3.4),
  order randomised per block, so pairing by repeat index is the design's intent.
- Statistic: ratio-of-medians median(adaptive)/median(static) (§5.2 wording).
- Primary: paired-block bootstrap — resample repeat indices with replacement
  jointly for both policies, 10,000 resamples, seed 20261212, percentile 95% CI.
- Sensitivity: unpaired bootstrap (independent resamples per policy).
- Secondary (§5.2): exact Wilcoxon signed-rank on paired differences.
- C1 PASS iff point median-ratio <=0.90 AND bootstrap 95% CI upper <1.00 (§1.2).
Outputs benchmarks/results/bootstrap_c1.json (new file; inputs untouched).
"""
from __future__ import annotations
import csv, itertools, json, pathlib, statistics

R = pathlib.Path("benchmarks/results")
SEED = 20261212
B = 10_000


def load_paired(csv_path, col="makespan_excl_prefill_s"):
    rows = list(csv.DictReader(open(csv_path)))
    by = {}
    for r in rows:
        by.setdefault(r["policy"], {})[int(r["repeat"])] = float(r[col])
    reps = sorted(next(iter(by.values())).keys())
    return {p: [by[p][i] for i in reps] for p in by}, reps


def boot_paired(a, s, rng_state):
    import random
    rng = random.Random(rng_state)
    n = len(a)
    stats = []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        ma = statistics.median(a[i] for i in idx)
        ms = statistics.median(s[i] for i in idx)
        stats.append(ma / ms)
    stats.sort()
    return stats[int(0.025 * B)], stats[int(0.975 * B) - 1], stats


def boot_unpaired(a, s, rng_state):
    import random
    rng = random.Random(rng_state + 1)
    n = len(a)
    stats = []
    for _ in range(B):
        ma = statistics.median(a[rng.randrange(n)] for _ in range(n))
        ms = statistics.median(s[rng.randrange(n)] for _ in range(n))
        stats.append(ma / ms)
    stats.sort()
    return stats[int(0.025 * B)], stats[int(0.975 * B) - 1], stats


def wilcoxon_exact(a, s):
    """Exact two-sided Wilcoxon signed-rank (no ties expected; ties -> averaged ranks, enumerated)."""
    diffs = [x - y for x, y in zip(a, s)]
    nonzero = [d for d in diffs if d != 0]
    n = len(nonzero)
    order = sorted(range(n), key=lambda i: abs(nonzero[i]))
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(nonzero[order[j + 1]]) == abs(nonzero[order[i]]):
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    w_plus = sum(r for r, d in zip(ranks, nonzero) if d > 0)
    w_minus = sum(r for r, d in zip(ranks, nonzero) if d < 0)
    w = min(w_plus, w_minus)
    # exact enumeration over sign assignments (2^n, n<=10 here by construction n=5)
    total = 0
    le = 0
    for mask in itertools.product([0, 1], repeat=n):
        wp = sum(r for r, m in zip(ranks, mask) if m)
        wm = sum(ranks) - wp
        total += 1
        if min(wp, wm) <= w:
            le += 1
    return {"W": w, "W_plus": w_plus, "W_minus": w_minus,
            "p_two_sided_exact": le / total, "n": n, "diffs": diffs}


def analyze(label, csv_name):
    data, reps = load_paired(R / csv_name)
    out = {"input_csv": csv_name, "repeats": reps, "seed": SEED,
           "B": B, "comparisons": {}}
    for other in ("static_ssd", "static_int8", "static_fp16", "ram_only", "static_recompute"):
        if other not in data or "adaptive" not in data:
            continue
        a, s = data["adaptive"], data[other]
        point = statistics.median(a) / statistics.median(s)
        lo_p, hi_p, _ = boot_paired(a, s, SEED)
        lo_u, hi_u, _ = boot_unpaired(a, s, SEED)
        out["comparisons"][other] = {
            "median_ratio_of_medians": point,
            "paired_ratios": [x / y for x, y in zip(a, s)],
            "median_paired_ratio": statistics.median(x / y for x, y in zip(a, s)),
            "bootstrap_paired_95ci": [lo_p, hi_p],
            "bootstrap_unpaired_95ci": [lo_u, hi_u],
            "wilcoxon": wilcoxon_exact(a, s),
            "C1_median_leg_le_0.90": point <= 0.90,
            "C1_bootstrap_upper_lt_1.00_paired": hi_p < 1.00,
        }
    print(f"=== {label} ({csv_name}) ===")
    for other, c in out["comparisons"].items():
        w = c["wilcoxon"]
        print(f"adaptive/{other}: ratio-of-medians={c['median_ratio_of_medians']:.4f} "
              f"paired95CI=[{c['bootstrap_paired_95ci'][0]:.4f},{c['bootstrap_paired_95ci'][1]:.4f}] "
              f"unpaired95CI=[{c['bootstrap_unpaired_95ci'][0]:.4f},{c['bootstrap_unpaired_95ci'][1]:.4f}] "
              f"wilcoxon_p={w['p_two_sided_exact']:.4f}")
    return out


def main():
    res = {
        "method": "paired-block bootstrap resampling repeat indices jointly; 10000 resamples; seed 20261212; percentile CI; statistic=ratio-of-medians (EXPERIMENT_DESIGN §5.2)",
        "v2": analyze("v2 (primary, single-pass controller)", "workload_shift_v2_20261212_170718.csv"),
        "v1": analyze("v1 (superseded O(n^2) controller, for completeness)", "workload_shift_20261212_165523.csv"),
    }
    c = res["v2"]["comparisons"]["static_ssd"]
    res["C1_verdict_v2_vs_ssd"] = {
        "median_leg_pass": c["C1_median_leg_le_0.90"],
        "bootstrap_upper_lt_1_pass_paired": c["C1_bootstrap_upper_lt_1.00_paired"],
        "formal_C1_PASS": bool(c["C1_median_leg_le_0.90"] and c["C1_bootstrap_upper_lt_1.00_paired"]),
        "note": "n=5 paired blocks; bootstrap percentile CI with n=5 is coarse/discrete — interpret with paired ratios and Wilcoxon.",
    }
    path = R / "bootstrap_c1.json"
    path.write_text(json.dumps(res, indent=2))
    print(f"\nwrote {path}")
    print("C1 formal verdict (v2 vs SSD):", res["C1_verdict_v2_vs_ssd"])


if __name__ == "__main__":
    main()
