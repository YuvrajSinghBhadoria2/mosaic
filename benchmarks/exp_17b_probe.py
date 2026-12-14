"""1.7B feasibility probe (NOT a preregistered cell): time ram_only and
adaptive tiered decode on SmolLM2-1.7B (prompt 512, gen 32, block 64, ample
budget) to decide whether a preregistered-style 1.7B subset is feasible.
Labels output as probe; no C-claims drawn from this script."""
from __future__ import annotations
import json, os, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from mosaic_driver import Session, tokenize
from exp_workload_shift import PARA_A

MODEL17 = os.environ.get("MOSAIC_MODEL_17B", "models/smollm2-1.7b-q8_0.gguf")


def main():
    ids = tokenize(MODEL17, PARA_A * 24)[:512]
    out = {"model": MODEL17, "prompt_len": len(ids), "gen_len": 32, "kind": "feasibility probe (not preregistered)"}
    for pol in ("ram_only", "adaptive"):
        s = Session(MODEL17, cap=4096, threads=4, tokens_per_block=64,
                    ssd_dir=f"build/exp_ssd/probe17_{pol}")
        try:
            t0 = time.perf_counter()
            s.new_sequence(0, ids)
            r = s.decode_tiered(0, pol, 32, lambda gp: None)
            out[pol] = {"wall_s": r["wall_s"], "generated_first8": r["generated"][:8],
                        "tok_per_s_end_to_end_incl_prefill": (512 + 32) / r["wall_s"]}
            print(f"{pol}: wall={r['wall_s']:.1f}s gen[:8]={r['generated'][:8]}", flush=True)
        finally:
            s.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    pathlib.Path(f"benchmarks/results/exp_17b_probe_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote benchmarks/results/exp_17b_probe_{ts}.json")


if __name__ == "__main__":
    main()
