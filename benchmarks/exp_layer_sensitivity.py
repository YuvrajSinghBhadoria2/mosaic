"""Per-layer INT8 KV sensitivity map (SmolLM2-135M, Exp F teacher-forced protocol).

Question: which layers' KV blocks can be INT8-compressed without breaking
argmax agreement vs RAM? Mirror of exp_f_ppl.py §4.3 method exactly (same
dataset/sha, 1792-token prefix round-trip, 256-token scored span), except the
INT8 round-trip is applied to ONE layer at a time (all other layers stay RAM).
Controls: ram (reference), int8_all (expect ~242/256 vs RAM per Exp F).
Output: benchmarks/results/exp_layer_sensitivity_<ts>.json + .csv (add-only).

Usage: python3 benchmarks/exp_layer_sensitivity.py [--layers 0,15,29]
"""
from __future__ import annotations
import argparse, csv, hashlib, json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
sys.path.insert(0, "benchmarks")
import numpy as np
from mosaic_driver import Session, MODEL_135M
from exp_f_ppl import load_eval_ids, logprob

OUT = pathlib.Path("benchmarks/results")


def run_arm(ids, int8_layers, tag):
    """int8_layers: None=ram reference, 'all'=all layers, else set of layers."""
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir=f"build/exp_ssd/lsens_{tag}", allow_lossy=True)
    try:
        if int8_layers not in (None,):
            s.int8_layers = set(range(s.n_layers)) if int8_layers == "all" else set(int8_layers)
        s.new_sequence(0, ids[:1792])
        s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        s.seqs[0]["len"] = 1792
        s.active = 0
        rt = 0.0
        if int8_layers is not None:
            pol = "static_int8" if int8_layers == "all" else "int8_layers"
            s.snapshot_active()
            t0 = time.perf_counter()
            s.place_dormant(0, pol)
            s.restore(0)
            rt = time.perf_counter() - t0
        nll = 0.0
        argmax_ok, preds = [], []
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            pred = int(np.argmax(logits))
            preds.append(pred)
            argmax_ok.append(pred == int(tok))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i)
                logits = s.fwd.logits().copy()
        return nll / 256.0, argmax_ok, rt, preds
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", default=None, help="comma list; default all 30 layers")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ids, file_sha, total_ids = load_eval_ids()
    print(f"eval ids sha={hashlib.sha256(np.asarray(ids, dtype='<i4').tobytes()).hexdigest()[:16]}... tokens={len(ids)}")
    layers = list(range(30)) if args.layers is None else [int(x) for x in args.layers.split(",") if x.strip()]

    results = {}
    # reference + control first (determinism rerun-asserted)
    for name, spec in (("ram", None), ("int8_all", "all")):
        nll1, ok1, rt1, p1 = run_arm(ids, spec, name + "_a")
        nll2, ok2, rt2, p2 = run_arm(ids, spec, name + "_b")
        assert abs(nll1 - nll2) < 1e-9 and ok1 == ok2 and p1 == p2, f"{name} nondeterministic!"
        results[name] = {"mean_nll_span": nll1, "ppl": float(np.exp(nll1)), "roundtrip_s": rt1, "preds": p1}
        print(f"{name:10s} PPL={np.exp(nll1):.4f} argmax_vs_truth={sum(ok1)}/256 rt={rt1:.2f}s (rerun-identical)")
    ram_preds, ram_ppl = results["ram"]["preds"], results["ram"]["ppl"]

    rows = []
    for L in layers:
        nll, ok, rt, preds = run_arm(ids, {L}, f"L{L}")
        vs_ram = sum(1 for a, b in zip(preds, ram_preds) if a == b)
        dppl = (float(np.exp(nll)) / ram_ppl - 1.0) * 100.0
        hit = vs_ram >= 251  # 98% of 256 = C7 argmax leg (250.88 -> >=251)
        results[f"layer_{L}"] = {"mean_nll_span": nll, "ppl": float(np.exp(nll)),
                                  "argmax_match_span_vs_ram": vs_ram, "delta_ppl_pct_vs_ram": dppl,
                                  "roundtrip_s": rt, "c7_argmax_leg_pass": bool(hit)}
        rows.append({"layer": L, "argmax_vs_ram": vs_ram, "delta_ppl_pct": round(dppl, 4),
                     "roundtrip_s": round(rt, 3), "c7_pass": hit})
        print(f"layer {L:2d}: argmax_vs_RAM={vs_ram}/256 ({vs_ram/256*100:.1f}%) dPPL={dppl:+.3f}% rt={rt:.2f}s {'PASS' if hit else 'fail'}", flush=True)

    for name in ("ram", "int8_all"):
        r = results[name]
        r["argmax_match_span_vs_ram"] = sum(1 for a, b in zip(r["preds"], ram_preds) if a == b)
        r["delta_ppl_pct_vs_ram"] = (r["ppl"] / ram_ppl - 1.0) * 100.0
        del r["preds"]
    safe = sorted((r for r in rows if r["c7_pass"]), key=lambda r: r["delta_ppl_pct"])
    out = {
        "experiment": "per-layer INT8 KV sensitivity (Exp F §4.3 protocol, one layer at a time)",
        "dataset": {"file_sha256": file_sha, "eval_tokens": 2048, "context_scored": 1792, "span": 256},
        "model": MODEL_135M, "n_layers": 30,
        "controls": {k: results[k] for k in ("ram", "int8_all")},
        "layers": {f"layer_{r['layer']}": {k: v for k, v in results[f"layer_{r['layer']}"].items() if k != "preds"} for r in rows},
        "c7_safe_layers_sorted_by_dppl": [r["layer"] for r in safe],
        "n_c7_safe_layers": len(safe),
        "criterion": "argmax_vs_RAM >= 251/256 (98%) per layer",
    }
    ts = time.strftime("%Y%m%d_%H%M%S")
    (OUT / f"exp_layer_sensitivity_{ts}.json").write_text(json.dumps(out, indent=2))
    with open(OUT / f"exp_layer_sensitivity_{ts}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["layer", "argmax_vs_ram", "delta_ppl_pct", "roundtrip_s", "c7_pass"])
        w.writeheader(); w.writerows(rows)
    print(f"\nwrote benchmarks/results/exp_layer_sensitivity_{ts}.json/.csv")
    print(f"C7-safe layers ({len(safe)}/30): {[r['layer'] for r in safe]}")


if __name__ == "__main__":
    main()
