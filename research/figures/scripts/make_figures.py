"""Master regeneration entry point (clean-checkout command):

    python3 research/figures/scripts/make_figures.py

Runs each Wave-1 figure script in a fresh interpreter (correct per-script
manifest hashes). Reads benchmarks/results/ only; never writes there.
Blocked in Wave 1 (not run): G2-dependent panels (script fixed, rerun
pending), A/C/I/H2 figures (remediation queue still running — Phase 4).
"""
from __future__ import annotations
import pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = ["fig00_cover.py", "fig06_statistical_evidence.py", "fig02_h_workload.py",
           "fig05_recompute_vs_ssd.py", "fig04_compression_quality.py",
           "fig07_ssd_patterns.py", "fig03_controller.py",
           "fig01_architecture.py", "fig01_dark.py", "fig08_architecture_svg.py"]


def main():
    only = sys.argv[1:] or SCRIPTS
    for name in only:
        print(f"=== {name} ===", flush=True)
        r = subprocess.run([sys.executable, str(HERE / name)])
        if r.returncode != 0:
            print(f"FAILED: {name} exit {r.returncode}")
            return r.returncode
    # contact sheets last (light)
    r = subprocess.run([sys.executable, str(HERE / "contact_sheets.py")])
    print("make_figures done" if r.returncode == 0 else "contact sheets failed")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
