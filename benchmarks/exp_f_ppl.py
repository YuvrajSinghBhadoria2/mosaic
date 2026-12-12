"""Exp F / C7 perplexity leg — preregistered method (EXPERIMENT_DESIGN §4.3).

Dataset (documented, reproducible): Project Gutenberg eBook #1342
"Pride and Prejudice" (public domain), https://www.gutenberg.org/files/1342/1342-0.txt
Downloaded to benchmarks/data/pride_and_prejudice.txt by this script if absent;
SHA-256 recorded in output. Gutenberg header/footer stripped at the standard
markers. Tokenized with the model's own GGUF tokenizer; first 2048 token ids
used (source text disjoint from all MOSAIC prompts by construction).

Method (§4.3 verbatim): teacher-forced scoring of tokens 0..1791 normally;
apply the codec round-trip to all non-pinned KV blocks (pin = current
incomplete block; block=16 tok in this run, so blocks covering 0..1791 are
complete and round-tripped); score the final 256 tokens (ids 1792..2047)
under the perturbed prefix vs RAM. ΔPPL = PPL_codec/PPL_RAM - 1 on that span.
Arms: ram (reference), int8, fp16, zlib (lossless control, expect exact 0),
ssd_raw (lossless control). Also argmax agreement on the scored span.
Deterministic: run twice in-process and assert identical NLL sums.
"""
from __future__ import annotations
import hashlib, json, pathlib, subprocess, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M

DATA = pathlib.Path("benchmarks/data/pride_and_prejudice.txt")
URL = "https://www.gutenberg.org/files/1342/1342-0.txt"
OUT = pathlib.Path("benchmarks/results")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_eval_ids(n_tokens=2048):
    if not DATA.exists():
        DATA.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sL", "--max-time", "120", "-o", str(DATA), URL], check=True)
    raw = DATA.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    start = text.find("*** START OF")
    if start >= 0:
        nl = text.find("\n", start)
        text = text[nl:]
    end = text.find("*** END OF")
    if end >= 0:
        text = text[:end]
    # Documented preprocessing: encode paragraph-by-paragraph; paragraphs
    # containing byte sequences outside the model vocab are SKIPPED
    # (deterministic; final id list is hashed in the output JSON).
    from tokenizer import Tokenizer
    from gguf import GGUF
    tok = Tokenizer(GGUF(MODEL_135M))
    ids = []
    skipped = 0
    for para in text.split("\n\n"):
        if len(ids) >= n_tokens:
            break
        try:
            ids.extend(tok.encode(para))
        except KeyError:
            skipped += 1
    print(f"tokenized {len(ids)} ids (skipped {skipped} out-of-vocab paragraphs)")
    return ids[:n_tokens], sha_bytes(raw), len(ids)


def logprob(logits, tok):
    m = float(np.max(logits))
    lse = m + float(np.log(np.sum(np.exp(logits - m))))
    return float(logits[tok] - lse)


def run_arm(ids, policy, tag):
    """policy: ram|int8|fp16|zlib|ssd. Returns (mean_nll_span, argmax_match_list, seconds)."""
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir=f"build/exp_ssd/ppl_{tag}")
    try:
        s.new_sequence(0, ids[:1792])
        s.fwd.reset()
        for pos, tok in enumerate(ids[:1792]):
            s.fwd.step(int(tok), pos)
        s.seqs[0]["len"] = 1792
        s.active = 0
        if policy != "ram":
            s.snapshot_active()
            t0 = time.perf_counter()
            s.place_dormant(0, {"int8": "static_int8", "fp16": "static_fp16",
                                "zlib": "static_zlib", "ssd": "static_ssd"}[policy])
            s.restore(0)
            rt = time.perf_counter() - t0
        else:
            rt = 0.0
        nll = 0.0
        argmax_ok = []
        preds = []
        t0 = time.perf_counter()
        logits = s.fwd.logits().copy()
        for i, tok in enumerate(ids[1792:2048]):
            pred = int(np.argmax(logits))
            preds.append(pred)
            argmax_ok.append(pred == int(tok))
            nll += -logprob(logits, int(tok))
            if i < 255:
                s.fwd.step(int(tok), 1792 + i)
                logits = s.fwd.logits().copy()
        return nll / 256.0, argmax_ok, time.perf_counter() - t0, rt, preds
    finally:
        s.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ids, file_sha, total_ids = load_eval_ids()
    ids_sha = sha_bytes(np.asarray(ids, dtype="<i4").tobytes())
    print(f"dataset sha256={file_sha} tokens_total={total_ids} eval2048 sha={ids_sha[:16]}...")
    results = {}
    ram_preds = None
    for policy in ("ram", "int8", "fp16", "zlib", "ssd"):
        nll1, ok1, t1, rt1, pred1 = run_arm(ids, policy, policy + "_a")
        nll2, ok2, t2, rt2, pred2 = run_arm(ids, policy, policy + "_b")
        assert abs(nll1 - nll2) < 1e-9 and ok1 == ok2 and pred1 == pred2, f"{policy} nondeterministic!"
        if policy == "ram":
            ram_preds = pred1
        vs_ram = sum(1 for a, b in zip(pred1, ram_preds) if a == b) if ram_preds is not None else 256
        results[policy] = {"mean_nll_span": nll1, "ppl": float(np.exp(nll1)),
                           "argmax_match_span_vs_truth": sum(ok1),
                           "argmax_match_span_vs_ram": vs_ram, "span_tokens": 256,
                           "score_seconds": t1, "roundtrip_seconds": rt1,
                           "deterministic_rerun": True}
        print(f"{policy:6s} PPL={np.exp(nll1):.4f} argmax_vs_truth={sum(ok1)}/256 argmax_vs_RAM={vs_ram}/256 roundtrip={rt1:.2f}s")
    ram_ppl = results["ram"]["ppl"]
    for p in results:
        results[p]["delta_ppl_pct_vs_ram"] = (results[p]["ppl"] / ram_ppl - 1.0) * 100.0
    # C7 argmax leg (§1.2): agreement with RAM-only trace argmax, NOT ground truth.
    c7 = (results["int8"]["delta_ppl_pct_vs_ram"] <= 2.0 and
          results["int8"]["argmax_match_span_vs_ram"] >= 0.98 * 256)
    out = {
        "experiment": "F (C7 leg) — preregistered §4.3 perplexity method",
        "dataset": {"source": "Project Gutenberg #1342 Pride and Prejudice",
                    "url": URL, "file_sha256": file_sha,
                    "eval_token_ids_sha256": ids_sha,
                    "tokens_total_available": total_ids, "eval_tokens": 2048,
                    "preprocessing": "paragraph-wise encode, out-of-vocab paragraphs skipped deterministically (see script)",
                    "context_tokens_scored_normally": 1792, "span_tokens": 256,
                    "note": "disjoint from all MOSAIC prompts (different source text)"},
        "model": MODEL_135M, "block_tokens": 16,
        "pin_policy": "current incomplete block only; all complete blocks round-tripped",
        "arms": results,
        "C7_int8_transparent": bool(c7),
        "C7_criterion": "ΔPPL <= +2.0% AND argmax >=98% on scored span (§1.2)",
    }
    ts = time.strftime("%Y%m%d_%H%M%S")
    (OUT / f"exp_f_ppl_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"\nΔPPL%%: int8={results['int8']['delta_ppl_pct_vs_ram']:+.3f} fp16={results['fp16']['delta_ppl_pct_vs_ram']:+.3f} "
          f"zlib={results['zlib']['delta_ppl_pct_vs_ram']:+.3f} ssd={results['ssd']['delta_ppl_pct_vs_ram']:+.3f}")
    print(f"C7 int8 transparent: {c7}")
    print(f"wrote benchmarks/results/exp_f_ppl_{ts}.json")


if __name__ == "__main__":
    main()
