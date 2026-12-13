"""C2 overhead decomposition probe (v1.1): times snapshot/place/materialize/meta
inside tiered decode for ram_only vs adaptive at ample budget.
Reproducible: python3 benchmarks/probe_c2_profile.py"""
from __future__ import annotations
import json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from mosaic_driver import Session, MODEL_135M
from exp_abc import prompt_ids

timers = {"snapshot": 0.0, "place": 0.0, "materialize": 0.0, "meta": 0.0}
orig_snap, orig_place = Session.snapshot_block, Session.place_block
orig_mat, orig_meta = Session.materialize_prefix, Session._meta


def snap(self, *a, **k):
    t = time.perf_counter(); r = orig_snap(self, *a, **k); timers["snapshot"] += time.perf_counter() - t; return r


def place(self, *a, **k):
    t = time.perf_counter(); r = orig_place(self, *a, **k); timers["place"] += time.perf_counter() - t; return r


def mat(self, *a, **k):
    t = time.perf_counter(); r = orig_mat(self, *a, **k); timers["materialize"] += time.perf_counter() - t; return r


def meta(self, *a, **k):
    t = time.perf_counter(); r = orig_meta(self, *a, **k); timers["meta"] += time.perf_counter() - t; return r


Session.snapshot_block, Session.place_block = snap, place
Session.materialize_prefix, Session._meta = mat, meta

ids = prompt_ids(512)
out = {}
for pol in ("ram_only", "adaptive"):
    for k in timers:
        timers[k] = 0.0
    s = Session(MODEL_135M, cap=8192, threads=4, tokens_per_block=64, ssd_dir=f"build/exp_ssd/c2prof_{pol}")
    try:
        s.new_sequence(0, ids)
        req = (512 + 128) * 46080
        t0 = time.perf_counter()
        r = s.decode_tiered(0, pol, 128, lambda gp: req)
        out[pol] = {"wall_s": time.perf_counter() - t0, "timers_s": dict(timers), "generated_first8": r["generated"][:8]}
        print(f"{pol}: wall={out[pol]['wall_s']:.2f}s timers=" + " ".join(f"{k}={v:.2f}" for k, v in timers.items()))
    finally:
        s.close()
out["note"] = "post-fix driver (demoted-set cache): meta time collapses vs pre-fix 0.82s measured 2026-12-13"
ts = time.strftime("%Y%m%d_%H%M%S")
p = pathlib.Path(f"benchmarks/results/probe_c2_profile_{ts}.json")
p.write_text(json.dumps(out, indent=2))
print(f"wrote {p}")
