"""Groupwise INT8 kill-test (whole-model C7 argmax leg, Exp F protocol).

Question: does finer-grained INT8 quantization (per-group scales along
kv_dim instead of current per-row scales) preserve argmax_vs_RAM >= 251/256
when applied to ALL KV blocks? Uses LlamaCppBackend directly: prime 1792
tokens (Exp F dataset), snapshot every block, numpy quantize->dequantize
with group size g along kv_dim, write back via llama_kv_copy_in (patch),
score the 256-token span teacher-forced vs RAM reference preds.
Arms: ram (reference), g=192 (≈current codec, expect ~244), 64, 32, 16, 8.
Kill criterion: any g with argmax_vs_RAM >= 251 AND deltaPPL <= +2% passes C7.
Output: benchmarks/results/exp_groupwise_int8_<ts>.json/.csv (add-only).
"""
from __future__ import annotations
import csv, json, pathlib, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
from llamacpp_backend import LlamaCppBackend
from mosaic_driver import MODEL_135M
from exp_f_ppl import load_eval_ids, logprob

OUT = pathlib.Path("benchmarks/results")
TPB = 16


def quant_dequant(x: np.ndarray, g: int) -> np.ndarray:
    """Symmetric per-group INT8 along last axis (kv_dim). x: [.., kv_dim]"""
    kv = x.shape[-1]
    assert kv % g == 0
    xr = x.reshape(-1, kv // g, g)
    scale = np.max(np.abs(xr), axis=2, keepdims=True) / 127.0
    scale = np.where(scale == 0, 1.0, scale)
    q = np.clip(np.round(xr / scale), -127, 127)
    return (q * scale).reshape(x.shape).astype(np.float32)


def score_span(be, ids, logits):
    nll, preds = 0.0, []
    for i, tok in enumerate(ids[1792:2048]):
        pred = int(np.argmax(logits)); preds.append(pred)
        nll += -logprob(logits, int(tok))
        if i < 255:
            logits = np.array(be.step(int(tok), be.position))
    return nll / 256.0, preds


def run_ram(ids):
    be = LlamaCppBackend(MODEL_135M, n_ctx=4096, threads=4, tokens_per_block=TPB)
    try:
        logits = None
        for tok in ids[:1792]:
            logits = np.array(be.step(int(tok), be.position))
        return score_span(be, ids, logits)
    finally:
        be.close()


def run_quant(ids, group):
    be = LlamaCppBackend(MODEL_135M, n_ctx=4096, threads=4, tokens_per_block=TPB)
    try:
        # prime all but last token, quantize, then step last token so scored
        # logits are produced under quantized KV (mirrors Exp F restore+score)
        for tok in ids[:1791]:
            be.step(int(tok), be.position)
        nblocks = 1791 // TPB  # complete blocks only (pin=incomplete block)
        t0 = time.perf_counter()
        for l in range(be.n_layers):
            for b in range(nblocks):
                K, V = be.get_kv_block(l, b)
                be.set_kv_block(l, b, quant_dequant(K, group), quant_dequant(V, group))
        rt = time.perf_counter() - t0
        logits = np.array(be.step(int(ids[1791]), be.position))
        nll, preds = score_span(be, ids, logits)
        return nll, rt, preds
    finally:
        be.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ids, file_sha, _ = load_eval_ids()
    print(f"eval tokens={len(ids)} sha={file_sha[:16]}...", flush=True)
    ram_nll, ram_preds = run_ram(ids)
    ram_ppl = float(np.exp(ram_nll))
    print(f"ram: PPL={ram_ppl:.3f}", flush=True)
    rows, arms = [], {}
    for g in (192, 64, 32, 16, 8):
        nll, rt, preds = run_quant(ids, g)
        vs = sum(1 for a, b in zip(preds, ram_preds) if a == b)
        dp = (float(np.exp(nll)) / ram_ppl - 1.0) * 100.0
        ok = vs >= 251 and dp <= 2.0
        arms[f"g{g}"] = {"argmax_vs_ram": vs, "delta_ppl_pct": round(dp, 4), "roundtrip_s": round(rt, 3), "c7_pass": bool(ok)}
        rows.append({"group": g, "argmax_vs_ram": vs, "delta_ppl_pct": round(dp, 4), "roundtrip_s": round(rt, 3), "c7_pass": ok})
        print(f"g={g:3d}: argmax_vs_RAM={vs}/256 ({vs/256*100:.1f}%) dPPL={dp:+.3f}% rt={rt:.2f}s {'C7-PASS' if ok else 'fail'}", flush=True)
    out = {"experiment": "groupwise INT8 kill-test (whole-model, Exp F protocol)",
           "dataset": {"file_sha256": file_sha, "eval_tokens": 2048, "span": 256},
           "ram_ppl": ram_ppl, "arms": arms,
           "kill_criterion": "any g>=192..8 with argmax>=251 AND dPPL<=+2% -> codec justified"}
    ts = time.strftime("%Y%m%d_%H%M%S")
    (OUT / f"exp_groupwise_int8_{ts}.json").write_text(json.dumps(out, indent=2))
    with open(OUT / f"exp_groupwise_int8_{ts}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["group", "argmax_vs_ram", "delta_ppl_pct", "roundtrip_s", "c7_pass"])
        w.writeheader(); w.writerows(rows)
    print(f"\nwrote benchmarks/results/exp_groupwise_int8_{ts}.json/.csv")


if __name__ == "__main__":
    main()
