"""AUD-20 regression: switch-before-first-generation must not read stale logits.

Baseline: uninterrupted generation from prompt A.
Switched: prompt A prefilled, prompt B prefilled (logits now B's), switch
back to A via restore(), then generate. First tokens must match baseline
token-exactly. Pre-fix, the first token was argmax of B's stale logits.

Run: needs libmosaic.dylib at repo root + vendor torchless kernel + model.
  MOSAIC_MODEL=/path/to/model.gguf python3 tests/test_aud20_restore_logits.py
"""
import os, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor" / "torchless"))
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "benchmarks"))

def run_baseline(Session, tokenize, model, ids_a, gen=8):
    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud20_base"))
    try:
        s.new_sequence(0, ids_a); s.prefill(0)
        return [s.step_generated(0)[0] for _ in range(gen)]
    finally:
        s.close()

def run_switched(Session, tokenize, model, ids_a, ids_b, gen=8):
    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud20_switch"))
    try:
        s.new_sequence(0, ids_a); s.prefill(0)   # A fed, pending=None (unprimed)
        s.new_sequence(1, ids_b)
        s.switch_to(1, "ram_only")               # snapshots A into blocks, restores B (len=0)
        s.prefill(1)                             # B fed
        for _ in range(4):
            s.step_generated(1)                  # B generates; logits now B's post-generation
        s.switch_to(0, "ram_only")               # restore A before any generation (pending=None)
        return [s.step_generated(0)[0] for _ in range(gen)]
    finally:
        s.close()

def main():
    from mosaic_driver import Session, tokenize, MODEL_135M
    model = os.environ.get("MOSAIC_MODEL", MODEL_135M)
    # Short prompts with distinct endings (repeated-sentence prompts can
    # coincidentally share the same next-token argmax, masking the bug).
    a = tokenize(model, "The history of the railway began in the early nineteenth century")
    b = tokenize(model, "The capital of France is")
    base = run_baseline(Session, tokenize, model, a)
    got = run_switched(Session, tokenize, model, a, b)
    print("baseline:", base)
    print("switched:", got)
    assert got == base, f"AUD-20 FAIL: switched {got} != baseline {base}"
    print("AUD-20 PASS: switch-before-first-generation token-exact vs baseline")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
