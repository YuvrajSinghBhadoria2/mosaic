# MOSAIC V3.0 — Final Report
Verdict: **PASS WITH LIMITATIONS** — core contribution (verified runtime
reclamation on macOS + Linux, multi-request isolation, policy comparison)
demonstrated; explicit gaps remain (below). Publication readiness NOT claimed.

Branch research/mosaic-v3. Frozen mosaic-v1.0=144094b intact (add-only
results). Repo PRIVATE. Head: see git log (this commit).

## Acceptance
- Real llama.cpp KV reclamation + restoration: PASS (macOS 135M −117MB/cycle; Linux tiny −32MB exact; faults 6/6 both platforms).
- Linux runtime: PASS (CI run 49092627835; tiny model — full-model Linux NOT TESTED, download blocked).
- Multi-request: PASS scoped (2 seqs interleaved, token-exact, isolation proven; no concurrent decode threads).
- Adaptive vs static baselines: PASS (replay: adaptive-heuristic==oracle 122 wasted vs static 148/LRU 172; live controller arm D).
- Multi-model/workloads: PARTIAL (135M n=10; 1.7B n=1 demo/sweep; Linux tiny).
- Compression/recompute: PARTIAL (live mechanics verified; C7 quality FAIL preserved; llama recompute NOT implemented).
- Reliability: PASS scoped (136 tests + ASan/UBSan + TSan clean; faults 6/6 ×2 platforms).
- Explorer/figures: PASS (21/21 QA; V3 sections generated from artifacts).
- Independent audit: round 10 PARTIAL -> fixes applied (script committed, labelling corrected).

## What changed in V3
Baseline reproduced; Linux runtime CI (3 iterations to green: lib names,
pipefail, prefill seq-sync bug found+fixed); stream-aware multi-seq patch;
prefill_batch; Linux measurand in experiment; tiny GGUF generator;
driver .so fallback; n=10 reps; policy replay; C8 exploratory negative;
sanitizers; fig15; explorer V3.
