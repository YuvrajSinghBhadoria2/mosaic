# MOSAIC — Final Technical Debt (summary; detail in research/TECHNICAL_DEBT.md)

1. SSD: file-per-block + per-file fsync dominates place cost; single-file
   layout measured (Exp E) but not adopted (would invalidate frozen evidence).
2. macOS-only verified; Linux/io_uring/ARM/AVX-512 BLOCKED (no hardware).
3. llama.cpp backend NOT_FEASIBLE without ggml KV-accessor port (stub refuses).
4. n=5 primaries, single machine/model for preregistered cells; 1.7B n=1 subset.
5. Manager recompute_tokens counts requests; driver counter is ground truth.
6. Full Exp D recompute arm NOT_FEASIBLE at measured scales (54-190x vs SSD).
