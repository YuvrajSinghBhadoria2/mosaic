# MOSAIC — Engineering Validation

Scope: C++17 core (`include/mosaic/`, `src/`), C ABI (`src/capi.cpp`),
Python driver (`python/mosaic_driver.py`), vendored Torchless (additive
KV-accessor patch only; upstream source preserved in
`~/open-discovery/torchless`, diff = 5 accessor functions at EOF of
`q8_gemv.c` + ctypes bindings — see `vendor/torchless/README_PATCH.md`).

## Verified (executed this project, evidence retained)
| Check | Result | Evidence |
|---|---|---|
| Clean Release build | PASS | fresh build_fresh 68/68 (independent audit reran clean build too) |
| Unit/integration suite | **68/68 PASS** (3 runs: Release, fresh, ASan+UBSan — last two by independent audit) | tests/test_main.cpp |
| Byte accounting | PASS | tests assert ram_used == payload and zero after erase; A/B peaks == budgets exactly |
| Lifecycle/refcount | PASS (by test) | duplicate-put rejected, double-erase rejected, sealed-once put semantics |
| SSD integrity | PASS | crc32 corruption rejected (test flips payload byte); file removed on erase_sequence |
| SSD write failure | PASS | injection flag -> demote fails, block stays RAM; succeeds after clearing |
| Compression correctness | PASS | RAW/ZLIB bit-exact; FP16 err <0.01 @|x|≤3; INT8 err <0.05, ratio ~0.25; corrupt zlib rejected |
| Recompute validity | PASS | mock-callback wiring test + real replay token-exact in H/A/B (logit diff 0.0 lossless) |
| Controller enforcement | PASS | unit: demotes to budget; no-pressure no-op; A peaks == budget; B replan=0 |
| Hysteresis/min-residency | PRESENT | min_residency_ticks gate in enforce_budget (default 2, driver-set in runs) |
| Concurrency | PASS (functional) | 4-thread put/get/erase hammer, memcmp-consistent; coarse manager mutex |
| Hardware gating | PASS | HwInfo cpuid/sysctl; accel path requires AVX2+F16C+FMA at runtime |
| Pressure monitor | PRESENT (heuristic) | macOS host_statistics64 / Linux meminfo; documented heuristic, hard budget enforced by accounting |

## Sanitizers
- ASan+UBSan: **PASS 68/68** (Debug, `-DMOSAIC_SANITIZERS=ON`) — verified by the
  independent audit with its own build.
- ThreadSanitizer: **PENDING** (scheduled post-queue; TSan + synchronized
  manager mutex makes races unlikely but unproven — do not claim).

## Known implementation limitations (honest)
- Coarse global mutex (correctness over parallelism); decode itself is
  single-sequence per ctx.
- SSD tier = one file per block + per-file fsync (place cost fsync-bound;
  single-file layout compared only at syscall level in Exp E).
- Manager `recompute_tokens` counts callback *requests* incl. cache hits
  (475,440/run) vs driver ground-truth tokens fed (1,656/run) — documented
  in BENCHMARK_RESULTS; use the driver counter.
- `materialize_locked` SSD path folds read+decompress timing into
  decompress stats (noted in code); SSD read timing separately calibrated
  via capi sync from tier counters.
- Destructor does not unlink SSD files (documented; erase paths do).
- ssd_write header codec field is written as 0 with codec carried in block
  meta (file self-description incomplete — integrity still crc-verified).

## Portability
POSIX storage only (open/pwrite/pread/fsync, F_NOCACHE guarded by
`#if defined(__APPLE__)`); no io_uring/Linux APIs in v1; pressure monitor
has macOS + Linux paths; AVX2 kernel gated at runtime with NumPy-oracle
fallback path labelled. Linux build untested (documented limitation).
