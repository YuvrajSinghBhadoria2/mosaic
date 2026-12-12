# MOSAIC — Experiment Reproduction Guide

Exact commands (repo root, sequential only — never run benchmarks concurrently).
All outputs land in `benchmarks/results/` as new timestamped files; historical
artifacts are never overwritten. Hardware: i7-9750H-class macOS (see
`docs/HARDWARE.md`); results on other hardware will differ in absolute times.

## Build + test
```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib
cp build/libmosaic.dylib ./libmosaic.dylib
./build/mosaic_tests            # 68 checks
./build/hw_probe                # runtime feature detection
# sanitizers (separate build dirs):
cmake -S . -B build-asan -DMOSAIC_SANITIZERS=ON -DCMAKE_BUILD_TYPE=Debug && cmake --build build-asan -j && ./build-asan/mosaic_tests
cmake -S . -B build-tsan -DCMAKE_BUILD_TYPE=Debug -DMOSAIC_BUILD_TORCHLESS=OFF \
  -DCMAKE_CXX_FLAGS="-fsanitize=thread" -DCMAKE_C_FLAGS="-fsanitize=thread" \
  -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=thread" -DCMAKE_SHARED_LINKER_FLAGS="-fsanitize=thread" \
  && cmake --build build-tsan --target mosaic_tests -j && ./build-tsan/mosaic_tests
```

## Experiments (each writes new timestamped CSV/JSON; see scripts for options)
```bash
python3 benchmarks/baseline_check.py --n 12                 # oracle parity + policy round-trips
python3 benchmarks/bootstrap_c1.py                          # C1 CI from existing H raw CSVs (read-only)
python3 benchmarks/exp_f_ppl.py                             # C7 PPL (downloads Gutenberg #1342, hashes logged)
python3 benchmarks/exp_j_mape.py                            # C8 held-out (freezes params before held-out)
python3 benchmarks/exp_e_ssd.py                             # Exp E SSD patterns
python3 benchmarks/exp_g2.py                                # Exp G expansion L<=2048
python3 benchmarks/exp_abc.py --exp A --reps 5              # Exp A stable budgets
python3 benchmarks/exp_abc.py --exp B --reps 5              # Exp B pressure step
python3 benchmarks/exp_abc.py --exp C --reps 5              # Exp C lengths (2048 reps=3 in script)
python3 benchmarks/exp_i_conc.py --reps 5                   # Exp I concurrency (corrected harness)
python3 benchmarks/exp_h2.py --trace low --reps 5           # H2 constant-low
python3 benchmarks/exp_h2.py --trace shift --reps 5         # H2 shift trace
python3 benchmarks/exp_workload_shift.py --repeats 5 --gen-per-seq 32 --prompt-repeat 2  # H reduced (historical v1/v2 protocol)
python3 benchmarks/analysis_c23456.py                       # C2-C6 analysis from completed artifacts
```

## Figures (after experiments; read-only on results)
```bash
python3 research/figures/scripts/make_figures.py            # all Wave-1+2 figures
python3 research/figures/scripts/qa_check.py                # exports + manifest hash verification
python3 research/figures/scripts/contact_sheets.py          # QA contact sheets
```

## Paper PDF
```bash
cd research && pandoc PAPER_DRAFT.md -o PAPER_DRAFT.pdf --pdf-engine=xelatex -V geometry:margin=2.4cm -V fontsize=10pt
```
(Math symbols in the markdown use $\le$ etc. with following space — required
for clean xelatex glyph rendering; verified 0 missing glyphs.)
