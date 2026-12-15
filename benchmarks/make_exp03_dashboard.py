"""EXP-03 frontier-style dashboard + charts from raw workload-shift CSVs.

Reads the fresh EXP-03 CSV (newest workload_shift_<ts>.csv in
benchmarks/results/) plus the historical v2 CSV, recomputes medians,
quality-class ratios and the paired bootstrap CI (same method/seed as the
historical bootstrap_c1: B=10000, seed 20261212), and emits:
  research/figures/exp03/makespans.png     medians + range whiskers, fresh vs historical
  research/figures/exp03/ratios.png        adaptive ratios vs SSD / INT8 / RAM-only
  research/figures/exp03/switch_phases.png snap/place/restore stacked means
  benchmarks/results/exp03_dashboard.html  self-contained tracker (progress + tables + charts)

Run AFTER the experiment completes: python3 benchmarks/make_exp03_dashboard.py
No benchmark execution; pure analysis of stored CSVs.
"""
import base64, csv, glob, html, json, pathlib, statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "benchmarks" / "results"
FIG = ROOT / "research" / "figures" / "exp03"
FIG.mkdir(parents=True, exist_ok=True)
HIST = RES / "workload_shift_v2_20261212_170718.csv"


def load_csv(path):
    rows = list(csv.DictReader(open(path)))
    return rows


def medians(rows):
    out = {}
    for pol in sorted({r["policy"] for r in rows}):
        vals = [float(r["makespan_excl_prefill_s"]) for r in rows if r["policy"] == pol]
        out[pol] = {"median": statistics.median(vals), "min": min(vals), "max": max(vals),
                    "n": len(vals), "match": sum(int(r["match0"]) + int(r["match1"]) for r in rows if r["policy"] == pol)}
    return out


def paired_bootstrap_ci(fresh_rows, pol_a, pol_b, B=10000, seed=20261212):
    """Ratio-of-medians paired bootstrap, mirroring historical bootstrap_c1 method."""
    import random
    a = [float(r["makespan_excl_prefill_s"]) for r in fresh_rows if r["policy"] == pol_a]
    b = [float(r["makespan_excl_prefill_s"]) for r in fresh_rows if r["policy"] == pol_b]
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    rng = random.Random(seed)
    ratios = []
    for _ in range(B):
        ia = [rng.randrange(n) for _ in range(n)]
        ratios.append(statistics.median([a[i] for i in ia]) / statistics.median([b[i] for i in ia]))
    ratios.sort()
    return ratios[int(0.025 * B)], ratios[int(0.975 * B)]


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Prefer EXP-03b (historical-config, prompt-repeat=2) for like-for-like
    # comparison vs historical v2; fall back to EXP-03 default-config run.
    fresh_files = sorted(glob.glob(str(RES / "workload_exp03b_2026*.csv"))) or \
        sorted(glob.glob(str(RES / "workload_shift_2026*.csv")))
    if not fresh_files:
        raise SystemExit("no fresh EXP-03 CSV found — run EXP-03 first")
    fresh_path = fresh_files[-1]
    fresh = load_csv(fresh_path)
    hist = load_csv(HIST) if HIST.exists() else []
    fm, hm = medians(fresh), (medians(hist) if hist else {})
    policies = ["ram_only", "static_ssd", "static_zlib", "static_fp16", "static_int8", "static_recompute", "adaptive"]
    policies = [p for p in policies if p in fm]
    labels = {"ram_only": "RAM-only\n(non-compliant tight)", "static_ssd": "static SSD\n(lossless)", "static_zlib": "static Zlib\n(lossless, over tight budget)",
              "static_fp16": "static FP16\n(lossy)", "static_int8": "static INT8\n(lossy)", "static_recompute": "static recompute",
              "adaptive": "ADAPTIVE\n(MOSAIC)"}

    # --- chart 1: medians fresh vs historical with range whiskers on fresh
    fig, ax = plt.subplots(figsize=(10, 5))
    x = list(range(len(policies))); w = 0.38
    ax.bar([i - w/2 for i in x], [fm[p]["median"] for p in policies], w, label="EXP-03 fresh (2026-12-14, n=5)")
    if hm:
        ax.bar([i + w/2 for i in x], [hm.get(p, {}).get("median", 0) for p in policies], w, label="Historical v2 (2026-12-12, n=5)", alpha=0.75)
    for i, p in enumerate(policies):
        ax.plot([i - w/2, i - w/2], [fm[p]["min"], fm[p]["max"]], color="black", linewidth=1.4)
    for i, pol in enumerate(policies):
        ax.text(i - w/2, fm[pol]["median"] * 1.18, f"{fm[pol]['median']:.1f}s", ha="center", fontsize=8)
    ax.set_yscale("log")
    ax.set_xticks(x); ax.set_xticklabels([labels.get(p, p) for p in policies], fontsize=8)
    ax.set_ylabel("Makespan excl. prefill (s, median of 5, log scale)")
    ax.set_title("Workload-shift makespan by policy: fresh EXP-03 vs historical v2\n(whiskers = fresh min–max across repeats)")
    ax.legend(); ax.grid(axis="y", alpha=0.3); fig.tight_layout()
    p1 = FIG / "makespans.png"; fig.savefig(p1, dpi=200); plt.close(fig)

    # --- chart 2: adaptive ratios
    if "adaptive" in fm:
        ad = fm["adaptive"]["median"]
        comps = [(c, ad / fm[c]["median"]) for c in policies if c != "adaptive" and c in fm]
        fig, ax = plt.subplots(figsize=(8.5, 4.2))
        ax.barh([c for c, _ in comps], [r for _, r in comps])
        ax.axvline(1.0, color="red", linestyle="--", label="parity (1.0×)")
        ax.axvline(0.90, color="gray", linestyle=":", label="C1 PASS line (0.90×)")
        for i, (_, r) in enumerate(comps):
            ax.text(r + 0.03, i, f"{r:.3f}×", va="center", fontsize=9)
        ax.set_xlabel("Adaptive makespan / comparator makespan (median ratio)")
        ax.set_title("Adaptive vs static policies (fresh EXP-03 medians)\n<1 = adaptive faster")
        ax.legend(); ax.grid(axis="x", alpha=0.3); fig.tight_layout()
        p2 = FIG / "ratios.png"; fig.savefig(p2, dpi=200); plt.close(fig)
    else:
        p2 = None

    # --- chart 3: switch phase means (fresh)
    phase_keys = [("switch_snapshot_s", "snapshot"), ("switch_place_s", "place"), ("switch_restore_s", "restore")]
    if all(k in fresh[0] for k, _ in phase_keys):
        fig, ax = plt.subplots(figsize=(10, 4.6))
        bottom = [0] * len(policies)
        for key, lab in phase_keys:
            vals = []
            for p in policies:
                rows = [r for r in fresh if r["policy"] == p]
                vals.append(statistics.mean(float(r[key]) for r in rows))
            ax.bar(policies, vals, bottom=bottom, label=lab)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_ylabel("Switch time total (s, mean over repeats)")
        ax.set_title("Where switch time goes: snapshot / place / restore (fresh EXP-03)")
        ax.tick_params(axis="x", rotation=18, labelsize=8)
        ax.legend(); ax.grid(axis="y", alpha=0.3); fig.tight_layout()
        p3 = FIG / "switch_phases.png"; fig.savefig(p3, dpi=200); plt.close(fig)
    else:
        p3 = None

    # --- ratios + bootstrap C1 legs (lossless-compliant at tight = SSD + recompute only;
    #     zlib/ram_only/fp16 footprints exceed the 87MB tight budget, int8 fits but is lossy)
    summary = {}
    if "adaptive" in fm:
        ad = fm["adaptive"]["median"]
        for c in ("static_ssd", "static_zlib", "static_int8", "static_fp16", "ram_only"):
            if c in fm:
                summary[c] = ad / fm[c]["median"]
        if "static_ssd" in fm:
            lo, hi = paired_bootstrap_ci(fresh, "adaptive", "static_ssd")
            summary["bootstrap_adaptive_vs_ssd_CI95"] = [round(lo, 4), round(hi, 4)]

    # --- HTML tracker dashboard (self-contained, charts embedded as base64)
    def embed(p):
        return "data:image/png;base64," + base64.b64encode(pathlib.Path(p).read_bytes()).decode() if p and pathlib.Path(p).exists() else ""
    match_line = {p: f"{fm[p]['match']}/320" for p in fm}
    policy_rows = "".join(
        f"<tr><td>{html.escape(p)}</td><td>{fm[p]['median']:.3f}</td><td>[{fm[p]['min']:.3f}, {fm[p]['max']:.3f}]</td>"
        f"<td>{hm.get(p,{}).get('median','—')}</td><td>{match_line[p]}</td></tr>" for p in policies)
    rep_rows = "".join(
        f"<tr><td>{html.escape(r['policy'])}</td><td>{r.get('repeat','')}</td><td>{float(r['makespan_excl_prefill_s']):.3f}</td>"
        f"<td>{r['match0']}+{r['match1']}</td><td>{float(r.get('ssd_bytes_read',0))/1e6:.1f} MB</td></tr>" for r in fresh)
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>MOSAIC EXP-03 — Workload-Shift Reproduction Tracker</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1100px;padding:0 1rem;color:#111}}
table{{border-collapse:collapse;margin:1rem 0}}th,td{{border:1px solid #ccc;padding:.35rem .6rem;text-align:right}}
th:first-child,td:first-child{{text-align:left}}img{{max-width:100%}}code{{background:#f3f3f3;padding:.1rem .3rem}}
.verdict{{background:#eef7ee;border:1px solid #9c9;padding:1rem}}</style></head><body>
<h1>MOSAIC EXP-03 — Full Workload-Shift Reproduction</h1>
<p>Preregistered protocol (repeats=5 × 7 policies = 35 reps, gen=32/seq, quantum=8,
prompts 3336/2904 tokens, budget ample 2× → tight 0.3× → ample). Fresh CSV:
<code>{html.escape(pathlib.Path(fresh_path).name)}</code>. Historical comparator:
<code>workload_shift_v2_20261212_170718.csv</code> (preserved, untouched).</p>
<div class="verdict"><b>Adaptive ratios (fresh medians):</b> {html.escape(json.dumps(summary, indent=1))}</div>
<h2>Makespan by policy (fresh vs historical)</h2><img src="{embed(p1)}">
<table><tr><th>Policy</th><th>Fresh median (s)</th><th>Fresh range</th><th>Historical median (s)</th><th>Token match</th></tr>{policy_rows}</table>
<h2>Adaptive ratios</h2><img src="{embed(p2)}">
<h2>Switch phase breakdown</h2><img src="{embed(p3)}">
<h2>Every repetition (raw)</h2>
<table><tr><th>Policy</th><th>Rep</th><th>Makespan excl prefill (s)</th><th>Match</th><th>SSD read</th></tr>{rep_rows}</table>
<p>Generated by <code>benchmarks/make_exp03_dashboard.py</code> from stored CSVs only.
Historical C7/C8 FAILs unchanged; C1 legs: vs best lossless-compliant static (PASS needs ≤0.90×),
vs lossy INT8 reported separately. Token match denominator 320 = 5 reps × 64 tokens.</p>
</body></html>"""
    out_html = RES / "exp03_dashboard.html"
    out_html.write_text(doc)
    print(f"fresh CSV: {fresh_path}")
    print("medians:", {p: round(fm[p]['median'], 3) for p in policies})
    print("ratios:", summary)
    print(f"wrote {p1} {p2} {p3} {out_html}")


if __name__ == "__main__":
    main()
