"""AUD-03 regression: _demoted cache must be refreshed from metas at tiered entry.

Mixed-mode hazard: seq0 blocks demoted to SSD via the switch path
(place_dormant, which does not maintain _demoted) leave the cache stale.
materialize_prefix trusts that cache; with a zeroed window (honest demotion
state) a stale cache silently skips restoration -> zero-KV decode.

This test proves (a) the cache is stale after dormant demotion, (b) the
decode_tiered *entry hook* (not a manual call) repopulates it, and
(c) with the window zeroed, mixed-mode generation is token-exact vs baseline.

Run: MOSAIC_MODEL=/path/model.gguf python3 tests/test_aud03_demoted_refresh.py
(needs libmosaic at repo root + vendor torchless kernel built)
"""
import os, sys, pathlib
import numpy as np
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

    # mixed mode: dormant-demote seq0 to SSD, restore, zero window, tiered decode
    s = Session(model, cap=2048, threads=4, tokens_per_block=16,
                ssd_dir=str(ROOT / "build" / "exp_ssd" / "aud03_mixed"))
    try:
        s.new_sequence(0, a); s.prefill(0)
        s.new_sequence(1, b)
        s.switch_to(1, "static_ssd")  # snapshot seq0 + dormant-demote seq0 to SSD
        nblocks = (len(a) + 15) // 16
        expected = {(l, blk) for blk in range(nblocks) for l in range(s.n_layers)}
        assert not (expected & s._demoted), "AUD-03 setup: cache unexpectedly fresh after dormant demote"
        print(f"stale cache confirmed: {len(expected & s._demoted)}/{len(expected)} entries after dormant demote")

        s.switch_to(0, "ram_only")  # restore seq0 window from SSD blocks
        # Prove the decode_tiered entry hook (no manual refresh): clear cache,
        # call with gen_n=0, cache must be repopulated from metas.
        s._demoted.clear()
        s.decode_tiered(0, "static_ssd", 0, lambda p: None, prompt_already_fed=True)
        assert expected.issubset(s._demoted), "AUD-03 FAIL: decode_tiered entry hook did not refresh _demoted"
        print("AUD-03 hook PASS: decode_tiered entry repopulates _demoted from metas")

        # Zero the window (honest demoted state): materialize_prefix must restore.
        for l in range(s.n_layers):
            s.fwd.kcache_array(l, s.cap, s.kv_dim)[:len(a)] = 0.0
            s.fwd.vcache_array(l, s.cap, s.kv_dim)[:len(a)] = 0.0
        out = s.decode_tiered(0, "static_ssd", 6, lambda p: None, prompt_already_fed=True)
        got = out["generated"]
    finally:
        s.close()
    print("baseline:", base)
    print("mixed tiered (zeroed window):", got)
    assert got == base, f"AUD-03 FAIL: mixed-mode {got} != baseline {base}"
    print("AUD-03 PASS: mixed switch->tiered generation token-exact vs baseline with zeroed window")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
