# MOSAIC V2 — Technical Debt
1. llama.cpp patch must be reapplied/rebased per upstream update; copy API supports unified KV + F32 only, single seq, full blocks in demo.
2. Recompute tier on llama.cpp NOT demonstrated (seq_rm+replay path exists in principle).
3. Linux: build+tests PASS in CI; benchmarks + llama.cpp runtime UNTESTED on Linux. ARM/AVX-512 BLOCKED.
4. SSD single-file layout still not adopted (file-per-block+fsync costs remain); atomic tmp+rename now landed.
5. Multi-model evidence n=1/arm (labelled); primary n>=10 multi-machine still future work.
6. Torchless AVX2-only kernel; NumPy fallback is reference-only.
