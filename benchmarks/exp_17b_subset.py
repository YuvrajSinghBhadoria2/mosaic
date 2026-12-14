"""1.7B tight-budget subset (ultimate-completion extension, NOT preregistered):
SmolLM2-1.7B prompt512 gen32 block64 at 35% of required KV budget, arms
ram_only (unbudgeted reference) / static_ssd / adaptive, n=1 each, labelled.
Purpose: cross-model feasibility evidence under pressure (probe was ample).
No C-criterion claimed from this script."""
from __future__ import annotations
import json, os, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from mosaic_driver import Session, tokenize
from exp_workload_shift import PARA_A

MODEL17 = os.environ.get("MOSAIC_MODEL_17B", "models/smollm2-1.7b-q8_0.gguf")
PROMPT, GEN, TIGHT = 512, 32, 0.35


def main():
    ids = tokenize(MODEL17, PARA_A * 24)[:PROMPT]
    out = {"model": MODEL17, "prompt_len": len(ids), "gen_len": GEN, "tight_frac": TIGHT,
           "kind": "cross-model subset probe (not preregistered, n=1 per arm)"}
    gens = {}
    for pol in ("ram_only", "static_ssd", "adaptive"):
        s = Session(MODEL17, cap=4096, threads=4, tokens_per_block=64,
                    ssd_dir=f"build/exp_ssd/sub17_{pol}")
        try:
            req = (PROMPT + GEN) * s.n_layers * s.kv_dim * 2 * 4
            budget = None if pol == "ram_only" else (lambda gp, r=int(req * TIGHT): r)
            s.new_sequence(0, ids)
            t0 = time.perf_counter()
            r = s.decode_tiered(0, pol, GEN, budget)
            wall = time.perf_counter() - t0
            gens[pol] = r["generated"]
            out[pol] = {"wall_s": wall, "generated_first8": r["generated"][:8],
                        "accounted_peak": max(r["accounted_samples"]) if r["accounted_samples"] else 0,
                        "required_bytes": req if pol != "ram_only" else None}
            print(f"{pol}: wall={wall:.1f}s first8={r['generated'][:8]}", flush=True)
        finally:
            s.close()
    out["tokens_match_ram"] = {p: gens[p] == gens["ram_only"] for p in gens}
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_17b_subset_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
