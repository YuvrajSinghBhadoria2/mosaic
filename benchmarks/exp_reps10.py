"""n=10 reps of llama.cpp adaptive-managed demo (135M, randomized order vs
unmanaged) — Phase F statistical-grade reps for phase-time distributions.
Reuses demo_llamacpp unmanaged/managed; reports median/IQR per phase."""
from __future__ import annotations
import json, os, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from demo_llamacpp import unmanaged, managed, PROMPT, TPB
from llamacpp_backend import LlamaCppBackend

MODEL = os.environ.get("MOSAIC_MODEL_135M", os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf"))


def main():
    be = LlamaCppBackend(MODEL, n_ctx=2048, threads=4, tokens_per_block=TPB)
    try:
        ids = be.tokenize(PROMPT * 30)[:256]
    finally:
        be.close()
    rng = random.Random(20261213)
    ref_toks = unmanaged(MODEL, ids)["tokens"]  # warm-up + deterministic reference
    walls = {"unmanaged": [], "adaptive": []}
    phases = {}
    match_all = True
    for rep in range(10):
        order = ["unmanaged", "adaptive"]
        rng.shuffle(order)
        for arm in order:
            if arm == "unmanaged":
                r = unmanaged(MODEL, ids)
                walls["unmanaged"].append(r["wall_s"])
            else:
                r = managed(MODEL, ids, "adaptive", ref_toks)
                walls["adaptive"].append(r["phases_s"]["snapshot_s"] + r["phases_s"]["demote_s"]
                                         + r["phases_s"]["restore_s"] + r["phases_s"]["gen2_s"])
                match_all &= (r["first_diverge_idx"] is None)
                for k, v in r["phases_s"].items():
                    if isinstance(v, float):
                        phases.setdefault(k, []).append(v)
        print(f"rep{rep} done", flush=True)
    def stats(xs):
        q = statistics.quantiles(xs, n=4, method="inclusive")
        return {"n": len(xs), "median": statistics.median(xs), "q1": q[0], "q3": q[2],
                "min": min(xs), "max": max(xs)}
    out = {"walls": walls, "wall_stats": {k: stats(v) for k, v in walls.items()},
           "phase_stats": {k: stats(v) for k, v in phases.items()}, "tokens_match_all_reps": match_all}
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_reps10_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(json.dumps(out["wall_stats"], indent=1)); print(f"wrote {p}")


if __name__ == "__main__":
    main()
