# MOSAIC — Final Reproduction Guide

## Clean build + tests (deterministic, ~2 min)
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
    cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib   # if kernel built
    cp build/libmosaic.dylib ./libmosaic.dylib
    ./build/mosaic_tests        # expect: 70 passed, 0 failed
    ./build/hw_probe            # hardware detection (never assumes AVX2)

## Integrity gates
    python3 benchmarks/orchestrator.py validate   # frozen tag 144094b intact, results add-only
    python3 benchmarks/smoke_adapter.py           # adapter token parity + stats fields

## Cheap probes (orchestrated, manifests in benchmarks/manifests/)
    python3 benchmarks/orchestrator.py dry-run probes
    python3 benchmarks/orchestrator.py run-suite probes --resume

## Historical preregistered suites (hours; opt-in per cell, never auto-run)
Exact commands + deviations: research/EXPERIMENT_REPRODUCTION.md.
Key artifacts: workload_shift_v2_* (H), ablations_* (C), exp_j_* (J/C8),
exp_f_selective2_* (F/C7), exp_i_20261212_224405 (I/C10, corrected rerun),
c2fix_ample_* (C2 v1.1), probe_c4_* (C4), exp_17b_subset_* (1.7B, n=1 labelled).

## Figures
    python3 research/figures/scripts/fig10_pareto.py   # likewise fig11, fig12 (stored data only)
    python3 research/explorer/build_explorer.py        # regenerate explorer HTML from artifacts
Hardware of record: MacBookPro16,1 i7-9750H 6C/12T 16GiB AVX2 macOS 26.7.3.
