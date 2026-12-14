"""AUD-17 regression: Session must refuse cleanly without AVX2/F16C/FMA.

Unit-testable without a non-AVX2 machine: the gate predicate and the
require_accel_kernel() refusal are exercised with injected values.
Run: python3 tests/test_aud17_simd_gate.py  (needs libmosaic built at repo
root or build/ for the import; the pure gate logic is also importable
when _lib is present, which driver load requires anyway.)
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "python"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "vendor" / "torchless"))

def main():
    import mosaic_driver as md
    # injected False -> clean MosaicError, not a crash
    try:
        md.require_accel_kernel(ok=False)
        raise AssertionError("gate did not refuse on ok=False")
    except md.MosaicError as e:
        assert "AVX2" in str(e), str(e)
    # injected True -> no raise
    md.require_accel_kernel(ok=True)
    # real machine check (this host has AVX2+F16C+FMA; if run elsewhere the
    # gate must agree with libmosaic rather than assume)
    real = md.accel_kernel_ok()
    assert isinstance(real, bool)
    print(f"AUD-17 gate test PASS (accel_kernel_ok on this host = {real})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
