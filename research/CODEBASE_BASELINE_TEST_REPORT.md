# MOSAIC — Codebase Baseline Test Report (audit execution, 2026-12-13)

All commands run on audit branch `research/mosaic-complete-codebase-audit`
(= v3 head `3ce1dc5`, zero source changes). Environment: MacBookPro16,1
i7-9750H 6C/12T, 16 GiB, macOS 26.7.3, pagesize 4096, clang 21.0.0,
Python 3.13.7, cmake Release.

| # | Command | Result |
|---|---|---|
| 1 | `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j` | exit 0 |
| 2 | `./build/mosaic_tests` | **136 passed, 0 failed** (exit 0) |
| 3 | `./build-v3asan/mosaic_tests` (ASan+UBSan Debug) | 136 passed, 0 failed |
| 4 | `./build-v3tsan/mosaic_tests` (TSan) | 136 passed, 0 failed, 0 TSan warnings |
| 5 | `python3 benchmarks/orchestrator.py validate` | PASS (tag intact, add-only, 7 code-file drifts expected) |
| 6 | `python3 benchmarks/test_reclamation_faults.py` | **6/6 PASS** (exit 0) → `test_reclamation_faults_20261213_162151.json` |
| 7 | `python3 research/figures/scripts/qa_check.py` | **21/21 PASS** |
| 8 | `python3 research/explorer/build_explorer.py` | regenerates with 2-line drift (embedded mtime, AUD-11); committed copy restored, tree clean |
| 9 | Deterministic CI (GitHub, Linux) | latest runs success (e.g. 49094162429); build+tests+validate only |
| 10 | Linux reclaim CI (run 49092627835) | success; experiment artifact + faults 6/6 in logs (not rerun in audit) |
| 11 | Header-corruption repro (subprocess) | **exit 137** (process killed on payload_bytes=2^40 resize) — AUD-01 |
| 12 | Truncated SSD repro | clean `get=0` (false) — correct |
| 13 | Header codec=99 repro | `get=1, equal=True` — header fields ignored — AUD-02 |
| 14 | Restart repro (new manager, same dir) | blocks=0, get=0, orphan .bin remains — AUD-02 |

## Not executed in this audit (with reason)
- Full preregistered benchmark suites (hours; frozen artifacts already
  audited rounds 1–10; rerunning would not change source-verdicts).
- llama.cpp rebuild/exp_reclamation rerun (auditor rounds 8–10 verified
  artifacts + patch identity; not an audit-of-code blocker).
- Torchless live Session mixed-mode (_demoted) repro — requires long
  model runs; classified SUSPECTED from code trace (AUD-03).
- Linux local execution (no Linux machine; CI evidence used instead).
- Valgrind (not available on macOS arm of clang toolchain here), fuzzing
  harness (does not exist in repo).

## Test-coverage assessment (honest)
Strong: codecs exactness/bounds, tier round-trips, payload CRC, write-fail
injection, atomicity .tmp, orphan cleanup, RAW property model, controller
budget invariants, distinct-block concurrency, reclamation faults.
Weak/absent: SSD header corruption/truncation variants (AUD-01/02 would
have been caught), restart recovery (absent feature), same-block contention,
demote_from_COMPRESSED/promote_from_DROPPED matrix, llams multi-seq >2,
reclaim at stream>1 with n_seq_max>2, partial-block (tc<tpb) reclaim spans,
C ABI null/invalid-arg fuzzing, driver mixed-mode _demoted invariant.

## Addendum (loop iteration 3): static analysis + claim spot-checks
- `clang++ --analyze` over src/*.cpp: 1 corroborated dead-store (AUD-13),
  1 false-positive null-deref (dispositioned by execution, see register).
- README/BENCHMARK_RESULTS spot-checks: "12/12 oracle" and C1 0.80/1.96
  ratios match artifacts; "68/68" in BENCHMARK_RESULTS.md is the frozen
  v1.0-era suite snapshot (current suite: 136 checks incl. property-loop
  iterations) — historical accuracy, not a current-code claim.
- No source modified; working tree clean except this addendum.

## Addendum (loop iteration 4): vendor diff + state re-verification
- git status clean at audit head; remote audit branch == local (2f58990).
- Vendored Torchless vs upstream diff: additions-only (see inventory addendum).
- No tests rerun this iteration (no source changes since iteration 3;
  baseline stands). No failures hidden.
