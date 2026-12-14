"""RES-01 regression: compress/decompress EMA rates must calibrate from measured deltas.

Pre-fix: mosaic_sync_costs never observed compress/decompress (void-cast
placeholders), so cost_decompress_s_per_byte stayed at prior 5e-9 forever and
calibrated flags were absent. Post-fix: after a compressed demote+get cycle,
stats_json (which syncs first) reports calibrated_compress/decompress=1 and a
measured decompress rate != prior.
Run (build libmosaic at repo root first): python3 tests/test_res01_sync_costs.py
"""
import ctypes, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
libpath = ROOT / "libmosaic.dylib"
if not libpath.exists(): libpath = ROOT / "libmosaic.so"
lib = ctypes.CDLL(str(libpath))
F32P = ctypes.POINTER(ctypes.c_float); CP = ctypes.c_void_p
lib.mosaic_create.restype = CP
lib.mosaic_create.argtypes = [ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.mosaic_put_block.argtypes = [CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, F32P, F32P]
lib.mosaic_put_block.restype = ctypes.c_int
lib.mosaic_move_block.argtypes = [CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
lib.mosaic_move_block.restype = ctypes.c_int
lib.mosaic_get_block.argtypes = [CP, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int, F32P, F32P]
lib.mosaic_get_block.restype = ctypes.c_int
lib.mosaic_stats_json.argtypes = [CP, ctypes.c_char_p, ctypes.c_int]
lib.mosaic_stats_json.restype = ctypes.c_int
lib.mosaic_destroy.argtypes = [CP]
TIER_COMP, CODEC_FP16 = 1, 2

def stats(h):
    buf = ctypes.create_string_buffer(8192)
    assert lib.mosaic_stats_json(h, buf, 8192) > 0
    return json.loads(buf.value.decode())

def main():
    tok, kd = 16, 192
    h = lib.mosaic_create(ctypes.c_ulonglong(1 << 30), b"", kd, 30, 16, 0, 0)
    assert h
    try:
        before = stats(h)
        assert before["calibrated_decompress"] == 0 and before["calibrated_compress"] == 0, before
        assert before["cost_decompress_s_per_byte"] == 5e-9 or abs(before["cost_decompress_s_per_byte"] - 5e-9) < 1e-12
        K = (ctypes.c_float * (tok*kd))(*([1.5] * (tok*kd)))
        V = (ctypes.c_float * (tok*kd))(*([2.5] * (tok*kd)))
        assert lib.mosaic_put_block(h, 5, 0, 0, 0, tok, K, V) == 1
        assert lib.mosaic_move_block(h, 5, 0, 0, TIER_COMP, CODEC_FP16) == 1
        ko = (ctypes.c_float * (tok*kd))(); vo = (ctypes.c_float * (tok*kd))()
        assert lib.mosaic_get_block(h, 5, 0, 0, ko, vo) == 1
        after = stats(h)  # stats_json syncs costs first
        assert after["calibrated_compress"] == 1, after
        assert after["calibrated_decompress"] == 1, after
        assert after["cost_decompress_s_per_byte"] != 5e-9, after["cost_decompress_s_per_byte"]
        assert after["cost_decompress_s_per_byte"] > 0
        print(f"RES-01 PASS: decompress rate calibrated to {after['cost_decompress_s_per_byte']:.3e} s/B (prior 5e-9)")
        return 0
    finally:
        lib.mosaic_destroy(h)

if __name__ == "__main__":
    raise SystemExit(main())
