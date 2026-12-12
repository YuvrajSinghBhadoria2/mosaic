# MOSAIC — Hardware Report (measured 2026-12-12)

Method: `system_profiler SPHardwareDataType`, `sysctl`, `sw_vers`, `df -h`,
`diskutil list`, compiler `--version` probes. Runtime re-detection is
implemented in `mosaic::HwInfo` / `tools/hw_probe` — this document is a
snapshot, not a substitute for runtime detection.

| Item | Value |
|---|---|
| Model | MacBookPro16,1 (MacBook Pro 16-inch, 2019) |
| CPU | Intel Core i7-9750H @ 2.60 GHz (Coffee Lake) |
| Physical / logical cores | 6 / 12 (`hw.physicalcpu`=6, `hw.ncpu`=12) |
| Hyper-threading | Enabled |
| RAM | 16 GiB (`hw.memsize`=17179869184) |
| L1i/L1d per core | 32 KiB / 32 KiB; L2 per core 256 KiB; L3 12 MiB (`hw.*cachesize`) |
| Cache line | 64 B |
| ISA (sysctl leaf7 + features) | AVX (1.0), AVX2, F16C, FMA, BMI1/2, SSE4.1/4.2, AES, PCLMULQDQ, RDRAND/RDSEED, MOVBE, POPCNT. **AVX-512: absent.** |
| OS | macOS 26.7.3 (25G342), Darwin 25.6.0 x86_64 |
| Storage | Internal NVMe (disk0, 500.3 GB GUID); APFS container disk1 241 GB; Data volume: 224 GiB total, 146 GiB used, **56 GiB free** at audit |
| Toolchain | Apple clang 21.0.0 (x86_64-apple-darwin25.6.0); GNU Make 3.81; CMake 4.4.4; git 2.51.0; Python 3.13.7 |
| Python pkgs | numpy 2.2.6, regex (Torchless tokenizer dep) |
| Libraries | zlib: SDK header + /usr/lib/libz.1.2.12.dylib present |

Engineering implications:
- AVX2+F16C+FMA path is legal on THIS machine only; MOSAIC must cpuid-gate it.
- 6 physical cores: Torchless upstream found 4 threads optimal (HT contention
  at 6). Default MOSAIC benchmarks pin threads=4, sweep {1,4,6} in ablations.
- 16 GiB RAM with macOS compressor active (`vm_stat`: ~4.1M pages stored in
  compressor): OS-level pressure is real but noisy → MOSAIC enforces its own
  byte budgets by accounting, and reports RSS via getrusage alongside.
- SSD: APFS on NVMe; warm-cache bandwidth order 1 GB/s+ (16 MiB probe).
  Cold-read methodology on macOS is limited (no drop_caches; `purge` needs
  sudo) — cold results will be labelled honestly or replaced by direct-I/O
  attempts (O_DIRECT is not well-supported on macOS; F_NOCACHE via fcntl is
  the platform mechanism and will be tested explicitly).
- No GPU is used by MOSAIC v1 (CPU-native mission). No Linux-only APIs assumed.
