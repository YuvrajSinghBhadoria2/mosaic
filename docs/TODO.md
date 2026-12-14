> **Superseded (2026-12-14):** this is the original Phase 0-8 checklist.
> All phases were executed (see PROJECT_STATUS.md). Remaining work is tracked
> by the Software Factory (`factory/state.json`: AUD-01..25 verified in local
> worktrees; GAP-02/03/05 + EXP-03 blocked on external resources). Unchecked
> boxes below are historical, not current backlog.

# MOSAIC — TODO (priority order)

## Phase 0 — audit (this iteration)
- [x] Inspect workspace, hardware, Torchless, llama.cpp
- [x] Write PROJECT_STATUS.md / TODO.md / DECISIONS.md / EXECUTION_LOG.md skeleton
- [x] docs/REPO_AUDIT.md, docs/HARDWARE.md, docs/ARCHITECTURE.md (v1)
- [ ] research/LITERATURE_REVIEW.md, RELATED_WORK_MATRIX.md, NOVELTY_HYPOTHESIS.md (subagents)
- [ ] research/EXPERIMENT_DESIGN.md (subagent)

## Phase 1 — baseline harness
- [ ] Vendor Torchless kernel with KV-accessor patch; build libq8.dylib via CMake
- [ ] tools/hw_probe: cpuid/sysctl feature detection + memory/storage probe (JSON out)
- [ ] Python baseline: RAM-only greedy decode (135M), verify vs NumPy oracle argmax; record tok/s

## Phase 2 — KV block manager (C++ core)
- [ ] include/mosaic/*.hpp + src/*.cpp: BlockManager, accounting, lifecycle, refcount
- [ ] Tests: alloc/free, accounting, invalid refs, concurrency hammer

## Phase 3 — memory tiers
- [ ] RAM tier + pressure monitor (macOS host_statistics; Linux /proc/meminfo fallback)
- [ ] SSD tier: POSIX pwrite/pread, header+crc32, fsync option, byte counters, error paths
- [ ] Tests: round-trip, corruption detection, write/read failure injection

## Phase 4 — compression + recomputation
- [ ] Codecs: Raw(lossless ref), Zlib(lossless), FP16(near-lossless), Int8Quant(lossy)
- [ ] Recompute interface: token-id retention + replay callback; C++ mock tests
- [ ] Measure: ratio, enc/dec time, max/mean abs error per codec on real KV

## Phase 5 — adaptive controller
- [ ] CostModel: EMA-calibrated per-action costs; decision log; hysteresis + min residency
- [ ] C ABI wrapper for Python driver; unit tests for policy/fallbacks

## Phase 6 — integration
- [ ] Python driver: sequence switching (snapshot/restore via tiers), policies enum
- [ ] Correctness: argmax parity vs RAM baseline per policy; lossy degradation reported

## Phase 7 — experiments
- [ ] Microbenchmarks: SSD read vs recompute crossover; codec costs
- [ ] Baselines: ram_only / static_ssd / static_int8 / static_fp16 / static_recompute / adaptive
- [ ] Workload-shift experiment (key), ablations (block size, budget), repeats>=5, CSV/JSON raw data

## Phase 8 — release
- [ ] docs/BUILD.md USAGE.md TESTING.md BENCHMARKING.md; README.md; PAPER_DRAFT.md
- [ ] Fresh-build verification from clean tree; final report
