"""AUD-18 regression: mosaic_get_block_cap refuses undersized buffers without writing.

Build libmosaic at repo root first (cp build/libmosaic.dylib ./). Run:
  python3 tests/test_aud18_get_block_cap.py
"""
import ctypes, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
libpath = ROOT / "libmosaic.dylib"
if not libpath.exists():
    libpath = ROOT / "libmosaic.so"
lib = ctypes.CDLL(str(libpath))
F32P = ctypes.POINTER(ctypes.c_float)
CP = ctypes.c_void_p
lib.mosaic_create.restype = CP
lib.mosaic_create.argtypes = [ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.mosaic_put_block.argtypes = [CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, F32P, F32P]
lib.mosaic_put_block.restype = ctypes.c_int
lib.mosaic_get_block_cap.argtypes = [CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, F32P, F32P, ctypes.c_ulonglong]
lib.mosaic_get_block_cap.restype = ctypes.c_int
lib.mosaic_destroy.argtypes = [CP]

def main():
    tok, kd = 16, 192
    need = tok * kd
    h = lib.mosaic_create(ctypes.c_ulonglong(1 << 30), b"", kd, 30, 16, 0, 0)
    assert h, "mosaic_create failed (build libmosaic at repo root first)"
    try:
        K = (ctypes.c_float * need)(*([1.5] * need))
        V = (ctypes.c_float * need)(*([2.5] * need))
        assert lib.mosaic_put_block(h, 5, 0, 0, 0, tok, K, V) == 1, "put_block failed"
        small_k = (ctypes.c_float * (need - 1))(*([-7.0] * (need - 1)))
        small_v = (ctypes.c_float * (need - 1))(*([-7.0] * (need - 1)))
        rc = lib.mosaic_get_block_cap(h, 5, 0, 0, small_k, small_v, need - 1)
        assert rc == 0, f"undersized cap must fail, got {rc}"
        assert all(x == -7.0 for x in small_k), "undersized call must write nothing"
        assert all(x == -7.0 for x in small_v), "undersized call must write nothing (v)"
        ok_k = (ctypes.c_float * need)()
        ok_v = (ctypes.c_float * need)()
        assert lib.mosaic_get_block_cap(h, 5, 0, 0, ok_k, ok_v, need) == 1, "exact cap must succeed"
        assert abs(ok_k[0] - 1.5) < 1e-6 and abs(ok_v[0] - 2.5) < 1e-6, "values round-trip"
        assert lib.mosaic_get_block_cap(h, 5, 0, 0, ok_k, ok_v, need + 100) == 1, "larger cap ok"
        assert lib.mosaic_get_block_cap(h, 99, 0, 0, ok_k, ok_v, need) == 0, "missing block fails"
        print("AUD-18 PASS: undersized refused without writes; exact/larger caps succeed")
        return 0
    finally:
        lib.mosaic_destroy(h)

if __name__ == "__main__":
    raise SystemExit(main())
