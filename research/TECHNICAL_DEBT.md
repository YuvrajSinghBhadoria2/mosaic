# MOSAIC — Technical Debt & Limitations

1. SSD tier file-per-block + per-file fsync dominates place cost (Exp E
   measured single-file layout faster; adopting it in BlockManager is
   future work, not done here to avoid invalidating v1.0/v1.1 evidence).
2. macOS x86_64 AVX2 only verified. Linux/io_uring/ARM: BLOCKED (no such
   hardware available); code paths for /proc/meminfo exist but untested.
3. llama.cpp backend: NOT_FEASIBLE without a ggml KV-accessor port
   (documented in FINAL_BACKEND_COMPATIBILITY.md); adapter stub refuses.
4. n=5 preregistered primaries; single machine; SmolLM2-135M primary,
   1.7B probe/subset only. Effect sizes reported with CIs where stored.
5. Manager recompute_tokens counts callback requests; driver counter is
   ground truth (documented in KNOWN_ISSUES.md #8, preserved historically).
6. Full Exp D recompute arm at all cells: NOT_FEASIBLE (54-190x measured
   cost vs SSD; subset evidence stands).
