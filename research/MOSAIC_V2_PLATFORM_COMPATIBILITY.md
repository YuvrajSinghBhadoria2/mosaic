# MOSAIC V2 — Platform Compatibility

| Platform | Build | Unit tests | Benchmarks | Backend |
|---|---|---|---|---|
| macOS x86_64 (i7-9750H) | PASS | PASS 136/136 | PASS (all v1/v1.1/V2 cells) | Torchless VERIFIED; llama.cpp VERIFIED (patched) |
| Linux x86_64 (GitHub runner) | PASS (CI run 49085764671) | PASS in CI | NOT TESTED (no benchmark run on Linux) | NOT TESTED (CPU backend dl path differs; untested) |
| ARM64 (Apple Silicon / Linux ARM) | NOT TESTED | NOT TESTED | NOT TESTED | BLOCKED (no hardware; Torchless kernel is AVX2 x86) |
| AVX-512 machines | NOT TESTED | — | — | BLOCKED (no hardware) |

Portability fixes landed via CI: <cmath>/<unistd.h>/<atomic> includes,
CMAKE_POSITION_INDEPENDENT_CODE, temp_directory_path in tests.
PressureMonitor: macOS host_statistics VERIFIED; Linux /proc/meminfo
code path exists, compiles in CI, runtime UNTESTED on Linux.
io_uring: NOT IMPLEMENTED (POSIX pwrite/pread only; measurable follow-up).
