"""AUD-24 regression: decode_tiered must maintain len == len(tokens) invariant.

Pre-fix: generated tokens were appended only to a local list, so after
decode_tiered len(seq) > len(tokens) and restore() (AUD-20 fix re-steps
tokens[len-1]) would break. Post-fix invariant holds and tiered generation
is token-exact vs uninterrupted baseline; switch round-trip after tiered
decode restores without invariant error.

Run: MOSAIC_MODEL=/path/model.gguf python3 tests/test_aud24_tiered_tokens.py
"""
import os, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor" / "torchless"))
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "benchmarks"))

def main():
    from mosaic_driver import Session, tokenize, MODEL_135M, MosaicError
    model = os.environ.get("MOSAIC_MODEL", MODEL_135M)
    a = tokenize(model, "The history of the railway began in the early nineteenth century. " * 4)[:128]
    b = tokenize(model, "The capital of France is")[:128]

    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud24_base"))
    try:
        s.new_sequence(0, a); s.prefill(0)
        base = [s.step_generated(0)[0] for _ in range(6)]
    finally:
        s.close()

    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud24_tiered"))
    try:
        s.new_sequence(0, a)
        out = s.decode_tiered(0, "ram_only", 6, lambda p: None)
        got = out["generated"]
        assert s.seqs[0]["len"] == len(s.seqs[0]["tokens"]), \
            f"AUD-24 FAIL: len={s.seqs[0]['len']} != len(tokens)={len(s.seqs[0]['tokens'])}"
        assert s.seqs[0]["tokens"][-6:] == got, "AUD-24 FAIL: generated tokens not appended to seqs[0][tokens]"
        print(f"AUD-24 invariant PASS: len==len(tokens)=={s.seqs[0]['len']}")
        # switch round-trip after tiered decode must not trip restore guard
        s.new_sequence(1, b)
        s.switch_to(1, "ram_only")
        s.switch_to(0, "ram_only")
        print("AUD-24 restore round-trip PASS: no invariant error after tiered decode")
    finally:
        s.close()
    print("baseline:", base)
    print("tiered:", got)
    assert got == base, f"AUD-24 FAIL: tiered {got} != baseline {base}"
    print("AUD-24 PASS: tiered generation token-exact vs baseline")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
