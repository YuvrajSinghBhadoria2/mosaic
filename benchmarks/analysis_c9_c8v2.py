"""C9 oracle bounds (Exp H v2 raw) + C8 model-v2 refit (Exp J stored cells).
Read-only on historical artifacts; writes analysis_c9_c8v2.json (new file).
Oracle labelling per EXPERIMENT_DESIGN §5.3: per-phase best static with free
switching = primary oracle; per-workload min = optimistic bound. Both are
ESTIMATES from aggregate switch sums (per-switch records not stored), and
are labelled as such — never presented as measured runs.
Model v2 (fit on calibration split ONLY, evaluated on stored held-out cells):
every op gets a per-block-call term: t = a*bytes + b*n_blocks (recompute:
a*L + b*L^2 unchanged in form, refit coefficients). No held-out leakage:
coefficients use calibration rows only."""
from __future__ import annotations
import json, pathlib, statistics
import numpy as np
import pandas as pd

R = pathlib.Path("benchmarks/results")
OUT = {}

# ---- C9 oracle from H v2 ----
H = pd.read_csv(R / "workload_shift_v2_20261212_170718.csv")
TRACE = [2.0, 2.0, 0.3, 0.3, 0.3, 0.3, 2.0, 2.0]  # fractions by switch index (exp_workload_shift)
def phase_of(k):
    return "tight" if TRACE[k] < 1.0 else "ample"

rows = []
for rep in sorted(H.repeat.unique()):
    sub = H[H.repeat == rep]
    # common decode residual per policy = excl - switch sums
    resid = {}
    switch_avg = {}
    for pol, g in sub.groupby("policy"):
        r = g.iloc[0]
        sw = float(r.switch_snapshot_s + r.switch_place_s + r.switch_restore_s)
        resid[pol] = float(r.makespan_excl_prefill_s) - sw
        switch_avg[pol] = sw / float(r.n_switches) if r.n_switches else 0.0
    n_sw = int(sub[sub.policy == "adaptive"].n_switches.iloc[0])
    # per-phase best static switch cost (avg per switch), compliant sets:
    # ample phase: any policy (budget 200% admits RAM footprint); tight: footprint<=budget policies = ssd, recompute, int8(lossy-separate)
    ample_best = min(switch_avg[p] for p in ["ram_only", "static_ssd", "static_int8", "static_fp16", "static_zlib", "static_recompute"])
    tight_best_lossless = min(switch_avg[p] for p in ["static_ssd", "static_recompute"])
    tight_best_any = min(switch_avg[p] for p in ["static_ssd", "static_int8", "static_recompute"])
    # common decode: median residual across lossless policies (same-engine token path)
    common = statistics.median(resid[p] for p in ["ram_only", "adaptive", "static_ssd", "static_zlib", "static_recompute"])
    n_ample = sum(1 for k in range(n_sw) if phase_of(k) == "ample")
    n_tight = n_sw - n_ample
    oracle_lossless = common + n_ample * ample_best + n_tight * tight_best_lossless
    oracle_any = common + n_ample * ample_best + n_tight * tight_best_any
    optimistic = min(float(sub[sub.policy == p].makespan_excl_prefill_s.iloc[0])
                     for p in ["static_ssd", "static_int8", "static_recompute", "ram_only"])
    rows.append({"rep": int(rep), "n_switches": n_sw, "n_ample": n_ample, "n_tight": n_tight,
                 "common_decode_s": common, "oracle_lossless_est_s": oracle_lossless,
                 "oracle_any_est_s": oracle_any, "optimistic_min_policy_s": optimistic,
                 "adaptive_s": float(sub[sub.policy == "adaptive"].makespan_excl_prefill_s.iloc[0])})
ad_med = statistics.median(r["adaptive_s"] for r in rows)
for key in ("oracle_lossless_est_s", "oracle_any_est_s", "optimistic_min_policy_s"):
    om = statistics.median(r[key] for r in rows)
    print(f"C9 {key}: oracle median={om:.3f}s adaptive/oracle={ad_med/om:.3f}")
OUT["C9"] = {"per_rep": rows, "adaptive_median_s": ad_med,
             "oracle_lossless_median_s": statistics.median(r["oracle_lossless_est_s"] for r in rows),
             "oracle_any_median_s": statistics.median(r["oracle_any_est_s"] for r in rows),
             "optimistic_median_s": statistics.median(r["optimistic_min_policy_s"] for r in rows),
             "method": "per-phase best-static switch averages from aggregate switch sums (approx; per-switch records not stored); common decode = median residual across lossless policies. LABELLED ESTIMATE, not a measured run.",
             "C9_pass_le_1.15_vs_lossless_oracle": None}
OUT["C9"]["C9_pass_le_1.15_vs_lossless_oracle"] = bool(ad_med / OUT["C9"]["oracle_lossless_median_s"] <= 1.15)

# ---- C8 model v2 refit ----
J = json.loads((R / "exp_j_20261212_180745.json").read_text())
cal = J["calibration"]
held = J["heldout_cells"]
KV = 46080

def nblocks(L, bs):
    return 30 * (L // bs)

def fit_a_b(rows_pts):
    A = np.array([[b, n] for b, n, _ in rows_pts], dtype=float)
    y = np.array([t for _, _, t in rows_pts], dtype=float)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return float(coef[0]), float(coef[1])

new_rates = {}
# ssd calibration rows are (bytes, nblocks, s) already
new_rates["ssd"] = fit_a_b(cal["ssd_rows_bytes_nblocks_s"])
# int8/fp16/zlib calibration rows are (bytes, s) at bs16 -> nblocks from bytes
for op in ("int8", "fp16", "zlib"):
    pts = []
    for nbytes, t in cal.get(f"{op}_rows_bytes_s", []) if f"{op}_rows_bytes_s" in cal else []:
        L = nbytes // KV
        pts.append((nbytes, nblocks(L, 16), t))
    new_rates[op] = fit_a_b(pts) if pts else None  # calibration rows not stored in exp_j json for these ops
# recompute refit (same quadratic form)
rc = cal["recompute_rows_L_s"]
A = np.array([[float(L), float(L * L)] for L, _ in rc]); y = np.array([t for _, t in rc], dtype=float)
coef, *_ = np.linalg.lstsq(A, y, rcond=None)
new_rates["recompute"] = (float(coef[0]), float(coef[1]))

def predict2(op, L, bs):
    if op == "recompute":
        a, b = new_rates["recompute"]
        return a * L + b * L * L
    if new_rates[op] is None:
        return float("nan")
    a, b = new_rates[op]
    return a * (L * KV) + b * nblocks(L, bs)

metrics2 = {}
for op in ("ssd", "int8", "fp16", "zlib", "recompute"):
    cells = [h for h in held if h["op"] == op]
    if new_rates[op] is None:
        metrics2[op] = {"MAPE_pct": None, "bias_pct": None, "n": len(cells),
                        "note": "calibration rows for this op were not stored in exp_j json; v2 refit requires re-measurement (queued)"}
        print(f"C8v2 {op}: NOT REFITTABLE from stored calibration (re-measure queued)")
        continue
    errs = [abs(predict2(op, h["L"], h["block"]) - h["actual_s"]) / h["actual_s"] for h in cells]
    bias = [ (predict2(op, h["L"], h["block"]) - h["actual_s"]) / h["actual_s"] for h in cells]
    metrics2[op] = {"MAPE_pct": statistics.mean(errs) * 100, "bias_pct": statistics.mean(bias) * 100, "n": len(cells)}
    print(f"C8v2 {op}: MAPE={metrics2[op]['MAPE_pct']:.1f}% bias={metrics2[op]['bias_pct']:+.1f}% (v1 MAPE {J['metrics'][op]['MAPE_pct']:.1f}% bias {J['metrics'][op]['bias_pct']:+.1f}%)")
OUT["C8_v2"] = {"rates": {k: (list(v) if v is not None else None) for k, v in new_rates.items()}, "metrics": metrics2,
                "note": "fit on calibration split only (stored exp_j calibration rows); evaluated on stored held-out cells; no new measurements, no leakage",
                "calibration_rows_available": {k: len(v) for k, v in cal.items()}}
(R / "analysis_c9_c8v2.json").write_text(json.dumps(OUT, indent=2))
print("wrote benchmarks/results/analysis_c9_c8v2.json")
