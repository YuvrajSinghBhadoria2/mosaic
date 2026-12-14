"""AUD-23 regression: direct q8lib import must refuse cleanly without AVX2+F16C+FMA.

Injected feature/machine unit checks (no non-AVX2 machine available) plus a
real import check on this host (gate passes, lib loads).
Run: python3 tests/test_aud23_q8lib_gate.py
"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor" / "torchless"))
sys.path.insert(0, str(ROOT / "benchmarks"))

def main():
    from kernels.q8lib import parse_cpu_features, require_simd
    feats = parse_cpu_features("AVX2 F16C FMA SSE4.2")
    assert feats == {"avx2", "f16c", "fma", "sse4.2"}
    require_simd(features="avx2 f16c fma", machine="x86_64")  # complete: no raise
    for missing_text, machine in [
        ("f16c fma", "x86_64"), ("avx2 fma", "x86_64"), ("avx2 f16c", "x86_64"),
        ("avx2 f16c fma", "arm64"), ("", "x86_64"),
    ]:
        try:
            require_simd(features=missing_text, machine=machine)
            raise AssertionError(f"gate did not refuse features={missing_text!r} machine={machine}")
        except RuntimeError as e:
            assert "AVX2" in str(e) or "x86_64" in str(e), str(e)
    print("AUD-23 injected gate PASS: missing-feature and non-x86 refused cleanly")
    print("AUD-23 real import PASS: q8lib loaded on this host (gate passed)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
