# MOSAIC V3 — Technical Debt (delta)
1. MOSAIC_KV_MMAP env is process-global (set/unset per backend instance documented; multi-backend same-process users must sequence creation).
2. llama.cpp patch rebasing per upstream update; stream-view assumption validated only n_seq_max<=2.
3. Linux runtime: CI-validated mechanics pending verdict; Linux benchmarks beyond tiny model NOT TESTED.
4. SSD single-file layout not implemented (Exp E evidence only).
5. Policy trace is schedule-derived (attention reads all blocks of active seq); finer-grained access (heads/pages) not modeled.
6. C8: calibration rows for int8/fp16/zlib not stored in Exp J artifact (limits refits); bias correction rejected exploratory.
