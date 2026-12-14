"""AUD-12 regression: mosaic_create must fail on invalid geometry, not default silently.

Build libmosaic at repo root first. Run: python3 tests/test_aud12_geometry.py
"""
import ctypes, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
libpath = ROOT / "libmosaic.dylib"
if not libpath.exists():
    libpath = ROOT / "libmosaic.so"
lib = ctypes.CDLL(str(libpath))
lib.mosaic_create.restype = ctypes.c_void_p
lib.mosaic_create.argtypes = [ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.mosaic_destroy.argtypes = [ctypes.c_void_p]

def create(kv, nl, tpb):
    return lib.mosaic_create(ctypes.c_ulonglong(1 << 30), b"", kv, nl, tpb, 0, 0)

def main():
    for args in [(0, 30, 16), (-1, 30, 16), (192, 0, 16), (192, -3, 16), (192, 30, 0), (192, 30, -16), (0, 0, 0)]:
        h = create(*args)
        assert not h, f"AUD-12 FAIL: invalid geometry {args} must return null, got handle"
    h = create(192, 30, 16)
    assert h, "valid geometry must succeed"
    lib.mosaic_destroy(h)
    h = create(64, 12, 8)
    assert h, "non-default valid geometry must succeed"
    lib.mosaic_destroy(h)
    print("AUD-12 PASS: invalid geometry rejected (null), valid geometries unaffected")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
