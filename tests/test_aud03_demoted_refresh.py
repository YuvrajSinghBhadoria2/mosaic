"""AUD-03 regression: _demoted cache must be refreshed from metas at tiered entry.

Mixed-mode scenario: seq0 blocks demoted to SSD via the switch path
(place_dormant, which does not maintain _demoted), then tiered decode on the
same Session. _refresh_demoted(seq0) must repopulate the cache from _meta,
and mixed-mode generation must stay token-exact vs an uninterrupted baseline.

Run: MOSAIC_MODEL=/path/model.gguf python3 tests/test_aud03_demoted_refresh.py
(needs libmosaic at repo root + vendor torchless kernel built)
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
    b = tokenize(model, "The capital of France is")[:128]

    # baseline: uninterrupted generation
    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud03_base"))
    try:
        s.new_sequence(0, a); s.prefill(0)
        base = [s.step_generated(0)[0] for _ in range(6)]
    finally:
        s.close()

    # mixed mode: dormant-demote seq0 to SSD, restore, tiered decode
    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud03_mixed"))
    try:
        s.new_sequence(0, a); s.prefill(0)
        s.new_sequence(1, b)
        s.switch_to(1, "static_ssd")  # snapshot seq0 + dormant-demote seq0 to SSD
        stale = set(s._demoted)
        nblocks = (len(a) + 15) // 16
        expected = {(l, blk) for blk in range(nblocks) for l in range(s.n_layers)}
        print(f"after dormant demote: _demoted={len(stale)} entries (stale cache), expected={len(expected)}")
        s._refresh_demoted(0)
        assert expected.issubset(s._demoted), "AUD-03 FAIL: _refresh_demoted did not repopulate cache from metas"
        print("AUD-03 refresh PASS: cache repopulated from _meta after dormant demotion")
        s.switch_to(0, "ram_only")  # restore seq0 window from SSD blocks
        out = s.decode_tiered(0, "static_ssd", 6, lambda p: None, prompt_already_fed=True)
        got = out["generated"]
    finally:
        s.close()
    print("baseline:", base)
    print("mixed tiered:", got)
    assert got == base, f"AUD-03 FAIL: mixed-mode {got} != baseline {base}"
    print("AUD-03 PASS: mixed switch->tiered generation token-exact vs baseline")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
