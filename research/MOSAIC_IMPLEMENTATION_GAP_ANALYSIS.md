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
