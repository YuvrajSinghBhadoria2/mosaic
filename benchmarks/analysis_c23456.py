"""C2-C6 analysis from COMPLETED artifacts only (Exp A/B/C + H2-low summary).
Reads: exp_A_20261212_191845{,_series}.json/csv, exp_B_*, exp_C_128/512/2048_*.
Never touches in-progress H2-shift files. Output: results/analysis_c23456.json.
Criteria (EXPERIMENT_DESIGN sec1.2):
 C2: A-ample adaptive median e2e <=1.05x RAM-only (+C4 overhead).
 C3: A-tight adaptive <=1.10x best compliant static (per budget cell).
 C4: decision_compute_s / wall_s <=2% (per-decision p95 not recorded -> partial).
 C5: accounted samples <= budget+1 block at >=99% points, never >budget+2 blocks.
 C6: lossless argmax 100% + logit maxdiff <=1e-3 (from CSV logit_maxdiff).
"""
from __future__ import annotations
import json, pathlib, statistics
import pandas as pd

R = pathlib.Path("benchmarks/results")
OUT = {}


def med(df, **kw):
    sub = df
    for k, v in kw.items():
        sub = sub[sub[k] == v]
    return float(sub.wall_s.median()) if len(sub) else None


# ---- Exp A ----
A = pd.read_csv(R / "exp_A_20261212_191845.csv")
A_ser = json.loads((R / "exp_A_20261212_191845_series.json").read_text())
print("A rows", len(A), "policies", sorted(A.policy.unique()))
# C2 ample
ram_ample = med(A, policy="ram_only", budget_frac=1.0)
ad_ample = med(A, policy="adaptive", budget_frac=1.0)
# C4 overhead ample + all
oh = A.copy()
oh["oh_frac"] = oh.decision_compute_s / oh.wall_s
ad_oh = oh[oh.policy == "adaptive"]
c2 = {"ram_ample_median_wall": ram_ample, "adaptive_ample_median_wall": ad_ample,
      "ratio": ad_ample / ram_ample if ram_ample else None,
      "C2_pass_le_1.05": bool(ad_ample / ram_ample <= 1.05) if ram_ample else None,
      "adaptive_overhead_frac_median": float(ad_oh.oh_frac.median()) if len(ad_oh) else None,
      "adaptive_overhead_frac_max": float(ad_oh.oh_frac.max()) if len(ad_oh) else None,
      "C4_le_2pct_median": bool(ad_oh.oh_frac.median() <= 0.02) if len(ad_oh) else None}
print("C2/C4(A):", c2)
# C3 tight: per budget frac, best compliant static = min median among statics with accounted_peak<=budget (per-run peak vs budget_bytes)
c3 = {}
for bf in (0.5, 0.25):
    sub = A[A.budget_frac == bf]
    budget = float(sub.budget_bytes.iloc[0])
    ad = med(A, policy="adaptive", budget_frac=bf)
    statics = {}
    for p in ["static_ssd", "static_int8", "static_zlib", "static_fp16"]:
        rows = sub[sub.policy == p]
        if len(rows):
            compliant = bool((rows.accounted_peak <= budget).all())
            statics[p] = {"median_wall": float(rows.wall_s.median()), "compliant_all_runs": compliant}
    comp = {p: v["median_wall"] for p, v in statics.items() if v["compliant_all_runs"]}
    best = min(comp.items(), key=lambda kv: kv[1]) if comp else (None, None)
    c3[str(bf)] = {"adaptive_median": ad, "best_compliant_static": best[0],
                   "best_compliant_median": best[1],
                   "ratio": ad / best[1] if best[1] else None,
                   "pass_le_1.10": bool(ad / best[1] <= 1.10) if best[1] else None,
                   "statics": statics}
    print(f"C3 budget={bf}: adaptive={ad:.2f} best={best} ratio={c3[str(bf)]['ratio']}")
# C6 from A
c6A = {}
for p in sorted(A.policy.unique()):
    sub = A[A.policy == p]
    c6A[p] = {"argmax_full_runs": int((sub.argmax_match == 128).sum()), "n": int(len(sub)),
              "logit_maxdiff_median": float(sub.logit_maxdiff.median()) if sub.logit_maxdiff.notna().any() else None,
              "logit_maxdiff_max": float(sub.logit_maxdiff.max()) if sub.logit_maxdiff.notna().any() else None}
print("C6(A):", c6A)
OUT["A"] = {"C2_C4": c2, "C3": c3, "C6": c6A}

# ---- Exp B (C5 replan + C6) ----
B = pd.read_csv(R / "exp_B_20261212_183432.csv")
OUT["B"] = {"C6": {p: {"argmax_full": int((B[B.policy == p].argmax_match == 128).sum()),
                       "logit_max": float(B[B.policy == p].logit_maxdiff.max())}
                   for p in sorted(B.policy.unique())},
            "replan_tokens": {p: sorted(B[B.policy == p].time_to_replan_tokens.tolist()) for p in sorted(B.policy.unique())}}
print("B replan:", OUT["B"]["replan_tokens"])

# ---- Exp C summaries (C2/C3 support across lengths) ----
C = {}
for tag in ("128", "512", "2048"):
    j = json.loads((R / f"exp_C_{tag}_20261212_192155.json" if tag == "128" else
                    R / f"exp_C_{tag}_20261212_193431.json" if tag == "512" else
                    R / f"exp_C_{tag}_20261212_204258.json").read_text())
    C[tag] = j["per_policy"]
print("C summaries loaded:", {k: list(v.keys()) for k, v in C.items()})
OUT["C"] = C

# ---- C5 from series sidecars (A + C_512): accounted vs budget per sample ----
def c5_check(series, budget_of, block_bytes, label):
    # series rows: policy/rep + accounted_samples; budget_of(row)->bytes per sample index unknown per-token budget fn:
    # For A: constant budget per (budget_frac) not stored in series rows; use CSV matching by (policy,rep,budget_frac) order alignment is unsafe -> use peak from CSV instead.
    return None

# CSV-based C5 proxy: accounted_peak vs budget_bytes per run (A and C_512/C_128/C_2048 CSVs)
def c5_from_csv(df, block_tokens=64):
    bb = block_tokens * 46080
    out = {}
    for (pol, bf), g in df.groupby(["policy", "budget_frac"]):
        budget = float(g.budget_bytes.iloc[0])
        out[f"{pol}@{bf}"] = {
            "runs": int(len(g)), "peak_over_runs": float(g.accounted_peak.max()),
            "budget": budget, "n_runs_peak_gt_budget_plus1blk": int((g.accounted_peak > budget + bb).sum()),
            "n_runs_peak_gt_budget_plus2blk": int((g.accounted_peak > budget + 2 * bb).sum())}
    return out

OUT["A"]["C5_csv_peak"] = c5_from_csv(A)
for tag, fn in (("128", "exp_C_128_20261212_192155.csv"), ("512", "exp_C_512_20261212_193431.csv"), ("2048", "exp_C_2048_20261212_204258.csv")):
    OUT["C"][tag + "_C5_csv_peak"] = c5_from_csv(pd.read_csv(R / fn))
print("C5 A (adaptive rows):", {k: v for k, v in OUT["A"]["C5_csv_peak"].items() if k.startswith("adaptive")})

# H2-low summary (completed; shift still running, not read)
h2l = json.loads((R / "exp_h2_low_20261212_210049.json").read_text())
OUT["H2_low"] = h2l["per_policy"]
print("H2-low per-policy medians:", h2l["per_policy"])

(R / "analysis_c23456.json").write_text(json.dumps(OUT, indent=2, default=str))
print("wrote benchmarks/results/analysis_c23456.json")
