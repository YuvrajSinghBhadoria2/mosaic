# Figure 1 — caption (redesigned, reference style v3)

**Figure 1. MOSAIC runtime and KV-cache tiers.** Torchless AVX2 decode
(top left) maintains the FP32 KV-cache window (K/V block rows, top center)
and reads the full prefix at every step. On snapshot, sealed KV blocks
enter the block manager, which accounts them against the adaptive
controller's RAM budget. The controller loop (right: Observe → Predict →
Rank → Demote → Execute, driven by an EMA-calibrated cost model) places
each block in the memory hierarchy (bottom): resident RAM (greige blocks;
restore = copy, 46,080 B/token FP32), compressed RAM in clay (zlib /
FP16 / INT8 codecs; restore = decompress per materialization), NVMe SSD
(dark taupe; restore = read + crc32 verify), or dropped with token ids retained
(hollow grey; restore = valid-prefix replay). Solid arrows = KV data flow
(including the restore return path at right); dashed clay = control
(budget, state, placement); dotted grey = measurement feedback into the
cost model. Results are shown in Figs. 2–7; this figure contains no
performance claims. Components verified against `src/block_manager.cpp`,
`src/cost_model.cpp`, `src/capi.cpp`, `python/mosaic_driver.py`, and the
vendored kernel accessors in `vendor/torchless/kernels/q8_gemv.c`
(see manifest). Tier/state names use implementation truth (no LZ4 codec
exists in MOSAIC; "DROPPED" = drop-for-recompute with tokens retained).
