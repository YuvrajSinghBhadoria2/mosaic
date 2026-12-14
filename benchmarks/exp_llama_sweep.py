"""llama.cpp multi-model MOSAIC subset (V2, labelled n=1/arm — exploratory).
Models (all present locally, GGUF): SmolLM2-135M Q8_0, SmolLM2-1.7B Q8_0,
SmolLM2-1.7B Q4_0. Arms per model: unmanaged vs adaptive-managed (real
controller demotion + eviction-simulated restore, see demo_llamacpp.py).
Tokens must match unmanaged for lossless arms. No criterion claimed."""
from __future__ import annotations
import json, os, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from demo_llamacpp import unmanaged, managed, PROMPT, TPB
from llamacpp_backend import LlamaCppBackend

_DEFAULT_MODELS_DIR = pathlib.Path(os.environ.get("MOSAIC_MODELS_DIR", "models"))
MODELS = {
    "smollm2-135m-q8_0": os.environ.get("MOSAIC_MODEL_135M", os.environ.get("MOSAIC_MODEL", str(_DEFAULT_MODELS_DIR / "smollm2-135m-q8_0.gguf"))),
    "smollm2-1.7b-q8_0": os.environ.get("MOSAIC_MODEL_17B", str(_DEFAULT_MODELS_DIR / "smollm2-1.7b-q8_0.gguf")),
    "smollm2-1.7b-q4_0": os.environ.get("MOSAIC_MODEL_17B_Q4", str(_DEFAULT_MODELS_DIR / "smollm2-1.7b-q4_0.gguf")),
}


def main():
    out = {"kind": "llama.cpp multi-model subset (n=1/arm, labelled exploratory)", "models": {}}
    for name, path in MODELS.items():
        if not pathlib.Path(path).exists():
            out["models"][name] = {"status": "MODEL_NOT_PRESENT"}
            print(f"{name}: missing, skipped", flush=True)
            continue
        be = LlamaCppBackend(path, n_ctx=2048, threads=4, tokens_per_block=TPB)
        try:
            ids = be.tokenize(PROMPT * 30)[:256]
            assert len(ids) == 256, len(ids)
            meta = {"n_layers": be.n_layers, "kv_dim": be.kv_dim, "prompt_len": len(ids)}
        finally:
            be.close()
        ref = unmanaged(path, ids)
        adm = managed(path, ids, "adaptive", ref["tokens"])
        out["models"][name] = {**meta, "unmanaged_wall_s": ref["wall_s"],
                               "adaptive_tokens_match": adm["first_diverge_idx"] is None,
                               "adaptive_n_match": adm["n_match_ref"],
                               "adaptive_phases_s": adm["phases_s"],
                               "adaptive_tier_counts": adm["phases_s"].get("tier_counts_after_demote")}
        print(f"{name}: unman={ref['wall_s']:.1f}s match={adm['n_match_ref']}/24 tiers={adm['phases_s'].get('tier_counts_after_demote')}", flush=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path(f"benchmarks/results/exp_llama_sweep_{ts}.json")
    p.write_text(json.dumps(out, indent=2))
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
