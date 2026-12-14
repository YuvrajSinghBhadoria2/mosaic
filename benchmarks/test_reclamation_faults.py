"""Fault tests for runtime reclamation (V2.1). Each check prints PASS/FAIL
with evidence; misuse-decode runs in a subprocess (expected crash = the
contract is enforced by the OS, documented as misuse detection, NOT a
correctness pass). Run: python3 benchmarks/test_reclamation_faults.py"""
from __future__ import annotations
import json, pathlib, subprocess, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
import numpy as np
import mosaic_driver as md
from mosaic_driver import _lib, _F32P, TIER_SSD, CODEC_RAW
from llamacpp_backend import LlamaCppBackend

import os as _os
MODEL = _os.environ.get("MOSAIC_TEST_MODEL",
    _os.environ.get("MOSAIC_MODEL_135M", _os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf")))
RAW = bool(_os.environ.get("MOSAIC_RAW_IDS"))
TEXT = "The history of the railway began in the early nineteenth century when steam locomotives first carried passengers. "
results = {}


def check(name, ok, detail=""):
    results[name] = {"pass": bool(ok), "detail": str(detail)[:200]}
    print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)


def fresh(kv_mmap=True, n=512):
    be = LlamaCppBackend(MODEL, n_ctx=4096, threads=4, tokens_per_block=16, kv_mmap=kv_mmap)
    if RAW:
        ids = np.random.default_rng(7).integers(3, 4096, size=n).tolist()
    else:
        ids = be.tokenize(TEXT * 30)[:n]
    be.prefill_batch(ids)
    return be


# T2: reclaim unwritten range -> -1
be = LlamaCppBackend(MODEL, n_ctx=4096, threads=4, tokens_per_block=16, kv_mmap=True)
try:
    r = be.reclaim_block(0, 3)
    check("T2_reclaim_unwritten", r == -1, f"rc={r}")
finally:
    be.close()

# T5: reclaim on non-mmap backend -> -1
be = fresh(kv_mmap=False, n=256)
try:
    r = be.reclaim_block(0, 0)
    check("T5_reclaim_nonmmap", r == -1, f"rc={r}")
finally:
    be.close()

# T3: double reclaim idempotent (second releases 0 new bytes, no error)
be = fresh(n=256)
try:
    r1 = be.reclaim_block(0, 0)
    r2 = be.reclaim_block(0, 0)
    check("T3_double_reclaim", r1 > 0 and r2 == 0, f"first={r1} second={r2}")
finally:
    be.close()

# T6: restore byte-exact after reclaim
be = fresh(n=256)
try:
    K0, V0 = be.get_kv_block(0, 0)
    r = be.reclaim_block(0, 0)
    be.set_kv_block(0, 0, K0, V0)  # copy_in remaps pages first
    K1, V1 = be.get_kv_block(0, 0)
    check("T6_restore_exact", r > 0 and np.array_equal(K0, K1) and np.array_equal(V0, V1),
          f"reclaimed={r} equal={np.array_equal(K0, K1) and np.array_equal(V0, V1)}")
finally:
    be.close()

# T1: corrupt SSD -> restore must fail loudly (no silent garbage)
be = fresh(n=256)
h = None
try:
    kv_dim = be.kv_dim
    h = _lib.mosaic_create(1 << 30, b"build/exp_ssd/fault_corrupt", kv_dim, be.n_layers, 16, 1, 0)
    K, V = be.get_kv_block(0, 0)
    _lib.mosaic_set_tokens(h, 0, (ctypes_arr := (md.ctypes.c_int * 4)(1, 2, 3, 4)), 4)
    assert _lib.mosaic_put_block(h, 0, 0, 0, 0, 16, K.ctypes.data_as(_F32P), V.ctypes.data_as(_F32P))
    assert _lib.mosaic_move_block(h, 0, 0, 0, TIER_SSD, CODEC_RAW)
    p = pathlib.Path("build/exp_ssd/fault_corrupt/blk_0_0_0.bin")
    data = bytearray(p.read_bytes()); data[-1] ^= 0xFF; p.write_bytes(bytes(data))
    Ko = np.empty_like(K); Vo = np.empty_like(V)
    ok = _lib.mosaic_get_block(h, 0, 0, 0, Ko.ctypes.data_as(_F32P), Vo.ctypes.data_as(_F32P))
    check("T1_corrupt_ssd_detected", not ok, f"get_block returned {ok} (crc must reject)")
finally:
    if h: _lib.mosaic_destroy(h)
    be.close()

# T4: decode with reclaimed-but-unrestored KV (subprocess; crash = misuse detected by OS)
child = r'''
import sys, os; sys.path.insert(0, "python")
import numpy as np
from llamacpp_backend import LlamaCppBackend
MODEL = os.environ.get("MOSAIC_TEST_MODEL", os.environ.get("MOSAIC_MODEL_135M", os.environ.get("MOSAIC_MODEL", "models/smollm2-135m-q8_0.gguf")))
be = LlamaCppBackend(MODEL,
                     n_ctx=4096, threads=4, tokens_per_block=16, kv_mmap=True)
ids = be.tokenize("The history of the railway began in the early nineteenth century. " * 30)[:256]
be.prefill_batch(ids)
for l in range(be.n_layers):
    be.reclaim_block(l, 0)
print("about to decode with unmapped KV (misuse)", flush=True)
lg = np.array(be.step(42, be.position))
print("SURVIVED argmax=", int(np.argmax(lg)), flush=True)
'''
proc = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=300)
crashed = proc.returncode not in (0,) and "SURVIVED" not in proc.stdout
check("T4_decode_unrestored_crashes", crashed,
      f"child rc={proc.returncode} survived={'SURVIVED' in proc.stdout}")

ts = time.strftime("%Y%m%d_%H%M%S")
out = pathlib.Path(f"benchmarks/results/test_reclamation_faults_{ts}.json")
out.write_text(json.dumps(results, indent=2))
npass = sum(v["pass"] for v in results.values())
print(f"{npass}/{len(results)} fault checks PASS; wrote {out}")
sys.exit(0 if npass == len(results) else 1)
