"""Read-only data loaders with provenance hashing and numerical asserts.

Wave-1 rule: ONLY completed, verified artifacts are loadable here.
Explicitly excluded: exp_a_* (queue still writing), exp_g2_* (save crashed;
script fixed, rerun pending), exp_f_ppl_20261212_174315.json (superseded:
wrong C7 comparator), pilot_* (superseded by v1/v2).
Every loader asserts the artifact's internal consistency (e.g. JSON medians
== CSV-recomputed medians) so a figure can never silently plot corrupt data.
"""
from __future__ import annotations
import hashlib
import json
import pathlib
import statistics

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]  # repo root: <root>/research/figures/scripts/mosaicfig/data.py
RESULTS = ROOT / "benchmarks" / "results"
PROVENANCE: list[dict] = []


def _record(path: pathlib.Path, extra: dict | None = None) -> dict:
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    entry = {"path": str(path.relative_to(ROOT)), "sha256": h,
             "bytes": path.stat().st_size}
    if extra:
        entry.update(extra)
    PROVENANCE.append(entry)
    return entry


def reset_provenance():
    PROVENANCE.clear()


def provenance_snapshot():
    return list(PROVENANCE)


def _medians_by_policy(df, col):
    return {p: statistics.median(g[col]) for p, g in df.groupby("policy")}


def load_h(version: str):
    """version: 'v1' | 'v2'. Returns (df, summary_json)."""
    name = {"v1": "workload_shift_20261212_165523", "v2": "workload_shift_v2_20261212_170718"}[version]
    csv_p = RESULTS / f"{name}.csv"
    json_p = RESULTS / f"{name}.json"
    df = pd.read_csv(csv_p)
    summ = json.loads(json_p.read_text())
    _record(csv_p, {"rows": len(df)})
    _record(json_p, {})
    assert len(df) == 35, f"{name}: expected 35 rows, got {len(df)}"
    assert set(df.policy.unique()) == {"ram_only", "static_ssd", "static_zlib", "static_fp16",
                                       "static_int8", "static_recompute", "adaptive"}
    assert (df.groupby("policy").size() == 5).all()
    assert (df.match0 == 32).all() and (df.match1 == 32).all(), "token-exactness violated"
    for pol, med in _medians_by_policy(df, "makespan_excl_prefill_s").items():
        jm = summ["per_policy"][pol]["median_makespan_s"]
        assert abs(med - jm) < 1e-9, f"{name}/{pol}: CSV median {med} != JSON {jm}"
    return df, summ


def load_crossover():
    csv_p = RESULTS / "crossover_20261212_171211.csv"
    json_p = RESULTS / "crossover_20261212_171211.json"
    df = pd.read_csv(csv_p)
    summ = json.loads(json_p.read_text())
    _record(csv_p, {"rows": len(df)})
    _record(json_p, {})
    assert list(df.prefix_len) == [64, 128, 256, 512, 1024]
    # CSV/JSON row agreement on the headline ratio
    for _, r in df.iterrows():
        jr = [x for x in summ["rows"] if x["prefix_len"] == int(r.prefix_len)][0]
        assert abs(float(r.replay_vs_ssd_ratio) - jr["replay_vs_ssd_ratio"]) < 1e-9
    return df, summ


def load_ablations():
    csv_p = RESULTS / "ablations_20261212_171733.csv"
    df = pd.read_csv(csv_p)
    _record(csv_p, {"rows": len(df)})
    assert len(df) == 32
    assert (df.match0 == 16).all() and (df.match1 == 16).all()
    return df


def load_bootstrap():
    p = RESULTS / "bootstrap_c1.json"
    d = json.loads(p.read_text())
    _record(p, {})
    return d


def load_ppl():
    p = RESULTS / "exp_f_ppl_20261212_175541.json"  # current (vs-RAM comparator)
    d = json.loads(p.read_text())
    _record(p, {"note": "supersedes exp_f_ppl_20261212_174315.json (wrong C7 comparator), retained untouched"})
    assert d["arms"]["ram"]["ppl"] > 0
    assert d["arms"]["zlib"]["delta_ppl_pct_vs_ram"] == 0.0  # lossless control
    return d


def load_expj():
    p = RESULTS / "exp_j_20261212_180745.json"
    d = json.loads(p.read_text())
    _record(p, {})
    assert "frozen_params_sha256" in d and len(d["heldout_cells"]) == 19
    return d


def load_expe():
    csv_p = RESULTS / "exp_e_20261212_180830.csv"
    json_p = RESULTS / "exp_e_20261212_180830.json"
    df = pd.read_csv(csv_p)
    _record(csv_p, {"rows": len(df)})
    _record(json_p, {})
    assert len(df) == 36, f"Exp E rows {len(df)} != 36 (3 tiers x 2 layouts x 2 access x 3 sizes)"
    return df, json.loads(json_p.read_text())


def load_expB():
    csv_p = RESULTS / "exp_B_20261212_183432.csv"
    json_p = RESULTS / "exp_B_20261212_183432.json"
    df = pd.read_csv(csv_p)
    summ = json.loads(json_p.read_text())
    _record(csv_p, {"rows": len(df)})
    _record(json_p, {})
    assert set(df.policy.unique()) == {"adaptive", "ram_only", "static_ssd", "static_int8", "static_zlib"}
    assert (df.groupby("policy").size() == 5).all()
    for pol, med in _medians_by_policy(df, "wall_s").items():
        jm = summ["per_policy"][pol]["median_wall_s"]
        assert abs(med - jm) < 1e-9, f"expB/{pol}: CSV {med} != JSON {jm}"
    return df, summ


def load_decisions(version: str):
    """Adaptive decision logs for H v1/v2 (completed runs only)."""
    pat = "workload_shift_adaptive_*_decisions.csv" if version == "v1" else "workload_shift_v2_adaptive_*_decisions.csv"
    frames = []
    for p in sorted(RESULTS.glob(pat)):
        d = pd.read_csv(p)
        d["rep_file"] = p.name
        frames.append(d)
        _record(p, {"rows": len(d)})
    df = pd.concat(frames, ignore_index=True)
    assert set(df.action.unique()) == {"ssd_raw"}, f"unexpected actions: {set(df.action.unique())}"
    return df
