"""AUD-25 regression: tiered decode exit must sync pending/generated for step_generated continuation.

Mixed mode: decode_tiered generates 4, then step_generated continues 6.
Must match uninterrupted baseline (10 step_generated). Pre-fix, step_generated
re-fed stale pending (reviewer probe: 216 vs baseline 6643 at that position).

Base includes AUD-24 fix (this branch stacks on factory/aud-24).
Run: MOSAIC_MODEL=/path/model.gguf python3 tests/test_aud25_tiered_exit_sync.py
"""
import os, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor" / "torchless"))
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "benchmarks"))

def main():
    from mosaic_driver import Session, tokenize, MODEL_135M
    model = os.environ.get("MOSAIC_MODEL", MODEL_135M)
    a = tokenize(model, "The history of the railway began in the early nineteenth century. " * 4)[:128]

    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud25_base"))
    try:
        s.new_sequence(0, a); s.prefill(0)
        base = [s.step_generated(0)[0] for _ in range(10)]
    finally:
        s.close()

    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud25_mixed"))
    try:
        s.new_sequence(0, a)
        out = s.decode_tiered(0, "ram_only", 4, lambda p: None)
        assert s.seqs[0].get("pending") is not None, "AUD-25 FAIL: pending not synced at tiered exit"
        assert s.seqs[0].get("generated") == out["generated"], "AUD-25 FAIL: generated not synced at tiered exit"
        cont = [s.step_generated(0)[0] for _ in range(6)]
        got = out["generated"] + cont
    finally:
        s.close()
    print("baseline:", base)
    print("mixed tiered->step_generated:", got)
    assert got == base, f"AUD-25 FAIL: {got} != baseline {base}"
    print("AUD-25 PASS: tiered->step_generated continuation token-exact vs baseline")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
