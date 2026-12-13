"""C2 ample-budget re-measurement (v1.1 driver): adaptive vs ram_only,
prompt512 gen128 block64 budget=100% required, reps5 randomized order.
Reproducible: python3 benchmarks/measure_c2fix.py"""
from __future__ import annotations
import json, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from exp_abc import run_cell

req = (512 + 128) * 46080
walls = {"ram_only": [], "adaptive": []}
gens = {}
rng = random.Random(20261212)
for rep in range(5):
    order = ["ram_only", "adaptive"]; rng.shuffle(order)
    for pol in order:
        r = run_cell("C2fix", pol, 512, 128, lambda gp: req, req, rep, "c2fix")
        walls[pol].append(r["wall_s"])
        gens.setdefault(pol, []).append(r["generated"])
        print(f"rep{rep} {pol} wall={r['wall_s']:.2f}s", flush=True)
med = {p: statistics.median(w) for p, w in walls.items()}
tok_match = all(a == b for a, b in zip(gens["adaptive"][0], gens["ram_only"][0]))
out = {"walls_s": walls, "medians_s": med, "ratio_adaptive_over_ram": med["adaptive"] / med["ram_only"],
       "first_rep_tokens_identical": tok_match,
       "note": "v1.0 Exp A ample medians were ram 10.35s adaptive 12.76s (ratio 1.233, C2 FAIL on v1.0 driver); this measures the v1.1 demoted-set-cache driver under identical protocol"}
ts = time.strftime("%Y%m%d_%H%M%S")
p = pathlib.Path(f"benchmarks/results/c2fix_ample_{ts}.json")
p.write_text(json.dumps(out, indent=2))
print(json.dumps({"medians": med, "ratio": out["ratio_adaptive_over_ram"], "tokens_identical_rep0": tok_match}, indent=1))
print(f"wrote {p}")
