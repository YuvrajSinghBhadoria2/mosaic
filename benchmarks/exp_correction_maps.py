"""Correction maps for INT8 damage (Exp F §4.3 protocol, teacher-forced).

Correction 1 — token-range selectivity: INT8 on ALL layers but only blocks
with token_start < cutoff (old KV compressed, recent KV exact).
Correction 2 — FP16 per-layer selectivity: FP16 on one layer at a time
(whole-model FP16 failed C7 at ~96%; per-layer damage may pass for many layers).
Controls: ram + int8_all + fp16_all (rerun-determinism asserted).
Criterion (C7 argmax leg): argmax_vs_RAM >= 251/256.
Output: benchmarks/results/exp_correction_maps_<ts>.json/.csv (add-only).
"""
from __future__ import annotations
import argparse, csv, hashlib, json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from mosaic_driver import Session, MODEL_135M
from exp_f_ppl import load_eval_ids, logprob

OUT = pathlib.Path("benchmarks/results")


def run_arm(ids, kind, layers=None, cutoff=None, tag="x"):
    """kind: ram | int8 | fp16. layers: set or 'all'. cutoff: token ts limit or None."""
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir=f"build/exp_ssd/corr_{tag}", allow_lossy=True)
    try:
        if kind == "int8":
            s.int8_layers = set(range(s.n_layers)) if layers == "all" else set(layers)
            s.tok_cutoff = cutoff
        elif kind == "fp16":
            s.fp16_layers = set(range(s.n_layers)) if layers == "all" else set(layers)
            s.tok_cutoff = cutoff
        s.new_sequence(0, ids[:1792])
        s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        s.seqs[0]["len"] = 1792
        s.active = 0
        rt = 0.0
        if kind != "ram":
            s.snapshot_active()
            t0 = time.perf_counter()
            s.place_dormant(0, "int8_layers" if kind == "int8" else "fp16_layers")
            s.restore(0)
            rt = time.perf_counter() - t0
        nll, argmax_ok, preds = 0.0, [], []
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            pred = int(np.argmax(logits))
            preds.append(pred); argmax_ok.append(pred == int(tok))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i)
                logits = s.fwd.logits().copy()
        return nll / 256.0, argmax_ok, rt, preds
    finally:
        s.close()


def score(name, nll, rt, preds, ram_preds, ram_ppl):
    vs = sum(1 for a, b in zip(preds, ram_preds) if a == b)
    dp = (float(np.exp(nll)) / ram_ppl - 1.0) * 100.0
    print(f"{name:28s} argmax_vs_RAM={vs}/256 ({vs/256*100:.1f}%) dPPL={dp:+.3f}% rt={rt:.2f}s {'C7-PASS' if vs >= 251 else 'fail'}", flush=True)
    return {"argmax_vs_ram": vs, "delta_ppl_pct": round(dp, 4), "roundtrip_s": round(rt, 3), "c7_pass": bool(vs >= 251)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="one cutoff arm + one fp16 layer only")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ids, file_sha, _ = load_eval_ids()
    print(f"eval sha={hashlib.sha256(np.asarray(ids, dtype='<i4').tobytes()).hexdigest()[:16]}...")

    # controls with rerun assertions
    ctl = {}
    for name, kind, layers in (("ram", "ram", None), ("int8_all", "int8", "all"), ("fp16_all", "fp16", "all")):
        nll1, ok1, rt1, p1 = run_arm(ids, kind, layers, None, name + "_a")
        nll2, ok2, rt2, p2 = run_arm(ids, kind, layers, None, name + "_b")
        assert abs(nll1 - nll2) < 1e-9 and ok1 == ok2 and p1 == p2, f"{name} nondeterministic!"
        ctl[name] = (nll1, rt1, p1)
        print(f"control {name}: rerun-identical", flush=True)
    ram_ppl = float(np.exp(ctl["ram"][0])); ram_preds = ctl["ram"][2]
    controls = {n: score(n, v[0], v[1], v[2], ram_preds, ram_ppl) for n, v in ctl.items()}

    rows, res = [], {"controls": controls}
    # Correction 1: token-range INT8 (all layers, old blocks only)
    cutoffs = [512] if args.smoke else [256, 512, 1024, 1536]
    corr1 = {}
    for co in cutoffs:
        nll, ok, rt, preds = run_arm(ids, "int8", "all", co, f"tok{co}")
        r = score(f"int8_tok<{co}", nll, rt, preds, ram_preds, ram_ppl)
        corr1[f"cutoff_{co}"] = r
        rows.append({"section": "token_range_int8", "key": co, **r})
    res["token_range_int8"] = corr1

    # Correction 2: FP16 per-layer
    layers = [15] if args.smoke else list(range(30))
    corr2 = {}
    for L in layers:
        nll, ok, rt, preds = run_arm(ids, "fp16", {L}, None, f"fp{L}")
        r = score(f"fp16_layer_{L}", nll, rt, preds, ram_preds, ram_ppl)
        corr2[f"layer_{L}"] = r
        rows.append({"section": "fp16_per_layer", "key": L, **r})
    res["fp16_per_layer"] = corr2
    res["fp16_c7_safe_layers"] = sorted(int(k.split("_")[1]) for k, v in corr2.items() if v["c7_pass"])

    out = {"experiment": "INT8 correction maps (token-range + FP16 per-layer), Exp F protocol",
           "dataset": {"file_sha256": file_sha, "eval_tokens": 2048, "context_scored": 1792, "span": 256},
           "model": MODEL_135M, **res,
           "criterion": "argmax_vs_RAM >= 251/256 (98%)"}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (OUT / f"exp_correction_maps_{ts}.json").write_text(json.dumps(out, indent=2))
    with open(OUT / f"exp_correction_maps_{ts}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["section", "key", "argmax_vs_ram", "delta_ppl_pct", "roundtrip_s", "c7_pass"])
        w.writeheader(); w.writerows(rows)
    print(f"\nwrote benchmarks/results/exp_correction_maps_{ts}.json/.csv")
    print(f"token-range passes: {[k for k,v in corr1.items() if v['c7_pass']]}")
    print(f"fp16-safe layers ({len(res['fp16_c7_safe_layers'])}/30): {res['fp16_c7_safe_layers']}")


if __name__ == "__main__":
    main()
