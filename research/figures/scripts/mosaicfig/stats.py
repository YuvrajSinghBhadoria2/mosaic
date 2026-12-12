"""Statistical helpers. Methods mirror the preregistration
(EXPERIMENT_DESIGN §5.2) and must not drift from benchmarks/bootstrap_c1.py:
paired-block bootstrap of ratio-of-medians, 10,000 resamples, seed 20261212,
percentile 95% CI (index convention int(0.025B) / int(0.975B)-1).
"""
from __future__ import annotations
import itertools
import random
import statistics

BOOTSTRAP_B = 10_000
BOOTSTRAP_SEED = 20261212


def bootstrap_ratio_of_medians_paired(a, s, B=BOOTSTRAP_B, seed=BOOTSTRAP_SEED):
    """Paired-block bootstrap: resample repeat indices jointly.
    Returns (point, lo, hi, dist_sorted) where point = median(a)/median(s)."""
    rng = random.Random(seed)
    n = len(a)
    point = statistics.median(a) / statistics.median(s)
    dist = []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        dist.append(statistics.median(a[i] for i in idx) /
                    statistics.median(s[i] for i in idx))
    dist.sort()
    return point, dist[int(0.025 * B)], dist[int(0.975 * B) - 1], dist


def wilcoxon_exact_paired(a, s):
    """Exact two-sided Wilcoxon signed-rank p-value by full enumeration."""
    diffs = [x - y for x, y in zip(a, s)]
    nz = [d for d in diffs if d != 0]
    n = len(nz)
    order = sorted(range(n), key=lambda i: abs(nz[i]))
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(nz[order[j + 1]]) == abs(nz[order[i]]):
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    w = min(sum(r for r, d in zip(ranks, nz) if d > 0),
            sum(r for r, d in zip(ranks, nz) if d < 0))
    le = 0
    total = 0
    for mask in itertools.product([0, 1], repeat=n):
        wp = sum(r for r, m in zip(ranks, mask) if m)
        total += 1
        if min(wp, sum(ranks) - wp) <= w:
            le += 1
    return {"W": w, "p_two_sided_exact": le / total, "n": n, "diffs": diffs}


def median_iqr(xs):
    xs = sorted(xs)
    med = statistics.median(xs)
    q1 = xs[len(xs) // 4] if len(xs) >= 4 else xs[0]
    q3 = xs[(3 * len(xs)) // 4] if len(xs) >= 4 else xs[-1]
    return med, q1, q3


def percentile(xs, q):
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, int(q * len(s))))]
