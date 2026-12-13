# MOSAIC — Claim Verification (documentation vs implementation)

| # | Claim (source) | Implementation | Evidence | Verdict |
|---|---|---|---|---|
| 1 | "Real munmap-based KV reclamation; RSS drops track unmapped bytes" (V2.1 report, V3 paper) | mmap buft + `llama_kv_reclaim` in patch; python `reclaim_block` | macOS −62.5/−117.0 MB per cycle ×2 runs; Linux −17056/−31952 KiB exact (run 49092627835); faults 6/6 | **VERIFIED** (scoped: unified/F32/dim0/single-stream-tested) |
| 2 | "Byte-exact restoration" (llama) | copy_in remap + memcpy; manager get_block | T6 `array_equal`; experiments token-exact ×3 cycles | **VERIFIED** |
| 3 | "Token-identical continued inference" | greedy decode both backends | demo/sweep/multiseq/reps artifacts | **VERIFIED** |
| 4 | "Adaptive controller demotes live (623 blocks)" | `enforce_budget` single-pass ranking (cost_model.cpp:46) | demo artifact `demoted_by_controller=623`; tier census sums | **VERIFIED** |
| 5 | "Policy comparison: adaptive matches oracle" (fig15, explorer) | replay `cost_adaptive` = next-phase-aware heuristic, NOT deployable controller | exp_policies.py replay(); auditor round-10 | **PARTIALLY VERIFIED** — numbers exact; label clarified post-audit (deployable evidence = arm D live runs) |
| 6 | "Multi-request support" (V3) | n_seq_max=2 interleaved, per-seq copy/reclaim | exp_multiseq token-exact both seqs + isolation | **PARTIALLY VERIFIED** — interleaved ≠ concurrent threads (no concurrent decode implementation) |
| 7 | "Linux runtime reclamation" (V3) | same code path on GH runner, tiny GGUF | run 49092627835 artifact+logs | **VERIFIED (tiny model)**; full-model Linux **NOT VERIFIED** |
| 8 | "SSD persistence / recovery" (various docs) | same-process write/read+CRC+atomic rename; **no restart recovery** | repro: restart blocks=0, orphan .bin stranded | **PARTIALLY VERIFIED** — persistence real; recovery NOT IMPLEMENTED |
| 9 | "Recompute tier" (llama backend) | Torchless: scratch replay ✓; llama: none | code search: no seq_rm/replay path in llamacpp_backend | **PARTIALLY VERIFIED** (Torchless only; docs state this) |
| 10 | "C7/C8 historical verdicts" | frozen artifacts untouched | checklists + audits rounds 1–10; analysis_c8_bias_exploratory (rejected) | **VERIFIED preserved** |
| 11 | "136 tests pass" | test_main.cpp CHECK count incl. property loop iterations | executed this audit: 136/136 ×3 builds | **VERIFIED** (count includes loop iterations, not 136 distinct cases) |
| 12 | "CI green on Linux" | deterministic workflow | GH runs success (49094162429 etc.) | **VERIFIED (build+tests+validate scope)** |
| 13 | "Explorer numbers trace to artifacts" | build_explorer.py reads results/ | rounds 7/10 greps; regen drift AUD-11 | **VERIFIED** (with AUD-11 drift nit) |
| 14 | "Torchless = only additive KV patch" | q8_gemv.c:1350-1360 five accessors | direct read | **VERIFIED** |
| 15 | "MADV_FREE ineffective on macOS" | standalone micro-tests | saved benchmarks/micro_* outputs (round-9 fix) | **VERIFIED** |
| 16 | "Snapshots inflate RSS ~180MB transiently (allocator retention)" | exp_reclamation phase samples | artifacts B: 631→814→704 MB | **VERIFIED** |
| 17 | README "all policies token-exact switch round-trips" | Torchless switch path | v1.0 artifacts + driver code paths | **VERIFIED** (lossless policies; lossy excluded by C7) |
| 18 | "Pressure-aware adaptation" (early docs) | PressureMonitor exists; **no consumer** in controller/driver | grep: pressure_ratio only in tests/hw_probe | **DOCUMENTATION ONLY / NOT INTEGRATED** (AUD-16) |
