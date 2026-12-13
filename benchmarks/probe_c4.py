"""C4 decision-overhead probe (v1.1): adaptive tiered run, tight budget,
reports decision_compute p50/p95/mean from libmosaic stats JSON.
Reproducible: python3 benchmarks/probe_c4.py"""
from __future__ import annotations
import json, pathlib, sys
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
from mosaic_driver import Session, tokenize, MODEL_135M

ids = tokenize(MODEL_135M, "The history of the railway began in the early nineteenth century when steam locomotives first carried passengers. " * 10)
s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/c4probe")
try:
    s.new_sequence(0, ids[:256])
    req = (256 + 64) * 46080
    r = s.decode_tiered(0, "adaptive", 64, lambda gp: int(req * 0.35))
    st = s.stats()
    ndec = len(s.decision_log().strip().splitlines()) - 1
    out = {"wall_s": r["wall_s"], "decision_compute_seconds": st.get("decision_compute_seconds"),
           "decision_calls": st.get("decision_calls"), "decision_p50_s": st.get("decision_p50_s"),
           "decision_p95_s": st.get("decision_p95_s"), "decision_mean_s": st.get("decision_mean_s"),
           "decision_log_rows": ndec,
           "per_decision_amortized_us": st.get("decision_compute_seconds", 0) / max(1, ndec) * 1e6,
           "compute_frac_of_wall": st.get("decision_compute_seconds", 0) / r["wall_s"]}
    ts = __import__("time").strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/probe_c4_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
finally:
    s.close()
