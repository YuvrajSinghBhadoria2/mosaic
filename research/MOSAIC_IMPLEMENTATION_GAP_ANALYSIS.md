# MOSAIC — Implementation Gap Analysis

| Capability | Class | Intended → Exists → Missing | Needed for claims? |
|---|---|---|---|
| SSD restart recovery + orphan .bin lifecycle | **NOT IMPLEMENTED** | Intended: durable tiers survive restart → Exists: same-process persistence, .tmp cleanup only → Missing: scan/adopt .bin files, header validation, codec from header | Yes for "persistence" durability claims; not for current measured results |
| SSD header validation (AUD-01/02) | **PARTIALLY IMPLEMENTED (defective)** | Header written (codec always 0!) but read ignores all fields except magic/payload_len/crc; huge payload_len kills process | Yes — data-integrity |
| llama.cpp recompute tier | **NOT IMPLEMENTED** | Intended: 4-tier symmetry → Exists: copy/reclaim only → Missing: seq_rm + token replay + restore, position safety | No (scoped out honestly) |
| Concurrent decode (threads) | **NOT IMPLEMENTED** | Intended: multi-request concurrency → Exists: interleaved single-path → Missing: thread-safe decode+reclaim exclusion design | Partially (claims scoped to interleaved) |
| n_seq_max > 2 | **IMPLEMENTED BUT UNTESTED** | Stream-aware patch generic; tested only =2 | No (scope stated) |
| PressureMonitor → controller feedback | **DOCUMENTATION ONLY** | Probe exists; no consumer | No (budget-driven control is the shipped mechanism) |
| Deployable predictive policy < oracle | **EXPERIMENTAL** | Replay heuristic == oracle on seq-structured trace only; real controller = cost ranking (live-verified) | Partially (fig15 labelling clarified) |
| Single-file SSD layout | **NOT IMPLEMENTED** | Exp E measured single-file faster sequential; shipped = per-block | No (perf optimization) |
| io_uring / async IO | **NOT IMPLEMENTED** | POSIX pwrite/pread only | No |
| Linux full-model benchmarks | **BLOCKED BY ENVIRONMENT** | Tiny-model Linux verified; HF download auth-blocked here | For generalization claims |
| ARM64 validation | **BLOCKED BY HARDWARE** | Page-size math generic; Torchless kernel AVX2-only | For portability claims |
| Same-block contention / mixed-mode driver invariant (AUD-03) | **IMPLEMENTED BUT INSUFFICIENTLY TESTED** | Distinct-block hammer only; _demoted cache invariant untested in mixed mode | Yes (silent-corruption risk if triggered) |
| C ABI exception safety | **PARTIALLY IMPLEMENTED (defective)** | No try/catch anywhere in capi/manager alloc paths | Yes (AUD-05) |
| Fuzzing harness (GAP-04) | **IMPLEMENTED (smoke) + VERIFIED** | Deterministic fuzz_smoke (codec_decode mutated/random + SSD file mutation) integrated; 200k+2100 cases release, 100k+1100 ASan, no crash | For robustness claims |
| Valgrind run (GAP-05) | **BLOCKED (unavailable)** | No valgrind on macOS host (not found); ASan+UBSan+TSan substituted (TSan on aud-02 branch; integrated TSan pending AUDIT-01) | No |

Defects vs future work: AUD-01..07/16 are defects in shipped code paths;
single-file SSD, io_uring, predictive ML, ARM are future opportunities,
not bugs.

## Verified-fix update (2026-12-14; merged into research/mosaic-software-factory)

| ID | Disposition | Evidence |
|---|---|---|
| AUD-01 | VERIFIED (df07677) | Payload bounds vs file size + cap before resize; 141/141 |
| AUD-02 | VERIFIED (efbe86a) | Real codec in header; field validation; recover_ssd() restart adoption; 175/175; review round1 FAIL->fix->PASS |
| AUD-03 | VERIFIED (456c654) | _refresh_demoted from metas at decode_tiered entry; mixed-mode token-exact with zeroed window |
| AUD-05 | VERIFIED (dcc1fdc) | C ABI try/catch boundaries; build+tests PASS (review quota limitation recorded) |
| AUD-08 | VERIFIED (29ad655) | Alignment pre-check before callback; locked fn copy; 145/145 |
| AUD-17 | VERIFIED (3549b76) | mosaic_accel_kernel_ok gate before kernel load; 141/141 + Python gate test |
| AUD-20 | VERIFIED (e9fa342) | restore() re-steps last token, primes pending; switched 8/8 token-exact (pre-fix first token 37 vs 216) |
| AUD-23/24 | READY (follow-ups) | q8lib direct-user gate bypass; decode_tiered tokens invariant |

## Loop-batch update (2026-12-14 #2, local worktrees, not pushed)

| ID | Disposition | Evidence |
|---|---|---|
| AUD-10 | VERIFIED (9d45964) | Orchestrator timeout+group kill; sleeper killed 2.3s; validate PASS |
| AUD-14 | VERIFIED (459e459) | INT8 scale finite/>0/<=1e30; 143/143 |
| AUD-18 | VERIFIED (ea6a76a) | get_block_cap under-lock capacity check; review FAIL->fix->PASS |
| AUD-07 | VERIFIED (c63b7e3) | Dead self-assign removed; 136/136 |
| AUD-11 | VERIFIED (62ab516) | Explorer byte-stable (sha-stable across regens+hashseeds) |
| AUD-12 | VERIFIED (0e43ed4) | Invalid geometry -> nullptr; ctypes PASS |
| AUD-13 | VERIFIED (503243c) | Dead stats/candidate code removed; tier-index guard; 136/136 |
| AUD-16 | VERIFIED (4be907b) | Controller samples os_pressure_ratio; docs corrected; 137/137 |
| AUD-15 | VERIFIED (a4a1e7a) | note_sequence_access documented deprecated no-op; 137/137 |
| AUD-24 | VERIFIED (15021d8) | decode_tiered tokens invariant + restore guard; live-model PASS |
| AUD-25 | VERIFIED (f8cd809) | Tiered exit pending/generated sync; continuation exact (stacked on AUD-24) |
| AUD-23 | VERIFIED (4f30b82) | q8lib load-time SIMD gate (leaf7-aware); injected+real PASS |
| AUD-19 | VERIFIED (coverage audit) | factory/evidence/AUD-19_COVERAGE.md; residuals honest |

Sanitizers on aud-02 branch: ASan+UBSan 175/175, TSan 175/175, 0 reports
(factory/evidence/SANITIZER_VALIDATION_2026-12-14.md). Valgrind NOT DONE;
fuzzing harness NOT DONE. Future-scope gaps (single-file SSD, io_uring,
concurrent decode, llama.cpp recompute tier): NOT APPLICABLE to committed
scope per original gap analysis (scoped out honestly), not defects.
Linux full-model (GAP-02) / ARM64 (GAP-03): BLOCKED (external).
