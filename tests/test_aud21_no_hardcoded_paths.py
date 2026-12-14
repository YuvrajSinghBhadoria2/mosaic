"""AUD-21 regression: no hardcoded user-specific absolute paths in source."""
from __future__ import annotations
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Source scope: benchmark scripts and python runtime/driver modules.
# Excludes historical results/ and __pycache__ (artifacts) and .git.
SCAN_DIRS = [ROOT / "benchmarks", ROOT / "python"]
SCAN_SUFFIXES = {".py", ".sh"}
FORBIDDEN = ["/Users/apple", "/home/", "C:\\\\Users\\\\"]  # user-specific absolute roots

def main() -> int:
    bad = []
    for d in SCAN_DIRS:
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if not p.is_file() or p.suffix not in SCAN_SUFFIXES:
                continue
            rel = p.relative_to(ROOT).as_posix()
            if "/__pycache__/" in f"/{rel}/" or rel.startswith("benchmarks/results/"):
                continue
            text = p.read_text(errors="ignore")
            for i, line in enumerate(text.splitlines(), 1):
                for pat in FORBIDDEN:
                    if pat in line:
                        bad.append(f"{rel}:{i}: {line.strip()}")
    if bad:
        print("FAIL: hardcoded user-specific path(s) found:")
        for b in bad:
            print(" -", b)
        return 1
    print("PASS: no hardcoded user-specific paths in scanned source files")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
