# MOSAIC: Memory-Orchestrated System for Adaptive Inference on CPUs
## Consolidated candidate (post-v1.1 + ultimate-completion; supersedes nothing — frozen v1.0 draft untouched)

### Abstract
We study CPU-only LLM inference under shifting memory pressure. MOSAIC is a
C++17 KV-cache block manager plus an online, EMA-calibrated cost-model
controller that chooses, per block (sequence, layer, token range), among RAM
retention, compression (Raw/Zlib/FP16/INT8), NVMe SSD offload, and valid
prefix recomputation, under a hard accounted-KV budget. On SmolLM2-135M
(Q8_0, Torchless AVX2 backend, i7-9750H/macOS), adaptive placement beats the
best lossless static policy under workload shift (paired median ratio 0.80×,
bootstrap 95% CI [0.646, 0.952], n=5). Fresh preregistered reproductions on
the independently audited code strengthen this: 0.599× (CI [0.589, 0.674])
at historical prompt scale and 0.592× (CI [0.473, 0.644]) at 10× prompt
scale on macOS, and 0.557× (CI [0.543, 0.604]) on Linux x86_64 — every
repetition token-exact. Lossless tiers are token-exact;
recomputation never wins at ≤2048 tokens (54–190× SSD restore cost). Two
preregistered quality/prediction criteria fail and are reported as negative
results: INT8 transparency (94.5% argmax agreement; best selective hybrid
249/256 < 251 required) and held-out cost prediction (INT8 MAPE 26.6% > 20%
after three model forms). A labelled 1.7B tight-budget subset (adaptive
83.7 s vs static-SSD 114.5 s, tokens identical, n=1) extends feasibility
evidence. We release the full measurement corpus, frozen v1.0 baseline,
and reproduction tooling accompany this report.

### 1. Introduction — question, identity, novelty scope
CPU-only inference makes KV memory a first-order constraint. Prior systems
(KVPR, MTDS, EVICPRESS, Stream2LLM, RDKV, …) combine retention/compression/
offload/recompute in GPU contexts; the broad combination is prior art. Our
falsifiable claim is narrower: *on CPU-only hardware with measured costs,
an online controller beats the best lossless static policy under shifting
pressure without violating quality gates.* Criteria C1–C10 were
preregistered (research/EXPERIMENT_DESIGN.md) and thresholds never relaxed.

### 2. System architecture
BlockManager tiers + codecs + EMA CostModel + AdaptiveController v2
(single-pass min predicted restore-cost/byte, hysteresis, min-residency)
over a vendored Torchless backend with an additive KV-accessor patch.
SSD tier: POSIX file-per-block, header+CRC32, fsync. Recompute: retained
token ids + real prefix replay only. Details: research/FINAL_SYSTEM_ARCHITECTURE.md.

### 3. Methodology
Hardware of record, models, workloads, budgets, n=5 primaries, randomized
ordering, bootstrap CIs (B=10000, seed 20261212), oracle construction as
labelled estimate, Exp I corrected rerun history — see
research/STATISTICAL_VALIDATION.md and EXPERIMENT_COMPLETION_MATRIX.md.
Raw CSV/JSON preserved unmodified since freeze; additions only.

### 4. Results (traceable; artifacts in benchmarks/results/)
C1 PASS* (0.80×, CI above). C2: v1.0 driver 1.233× FAIL preserved; v1.1+
demoted-set-cache driver 0.999× (profiled cause removed). C4 PASS
instrumented (p95 0.44 ms/call). C7 FAIL, C8 FAIL (three model forms
exhausted; v1 retained). C9 PASS vs lossless oracle EST (1.11×), FAIL vs
any-policy EST (2.15×) — both reported. C10 PASS (0.753×, N=2 tight).
Fresh C1 reproductions (2026-12-15; protocol unchanged, 35 reps each,
all token-exact 320/320 per policy; see addendum below): macOS historical
scale 0.599× vs static-SSD (CI entirely <0.90×), macOS 10× prompts 0.592×,
Linux x86_64 0.557× — while lossy static INT8 remains faster than adaptive
(2.8–4.6×) at every scale, so the quality-class boundary of C1 stands.
Figures fig10–fig12 (Pareto, residuals, oracle+overhead) generated from
stored artifacts with provenance manifests; EXP-03 dashboard charts in
research/figures/exp03/ (makespans, ratios, switch phases, cross-platform).

![C1 lossless leg (adaptive / static-SSD median ratio) across runs and OSes; whiskers are paired-bootstrap 95% CIs. All fresh runs token-exact.](figures/exp03/cross_platform.png)

![Pareto view (Exp H v2): median makespan vs median SSD bytes written; open markers are lossy reference-only (C7 FAIL). Budget sweep at right is adaptive-only (ablations, n=2/cell).](figures/final/premium/fig10_pareto.png)

### 5. Failure analysis & limitations
INT8 degrades argmax agreement below transparency threshold for every
selective scheme tried; cost prediction for INT8 restore is systematically
biased (+22.7%) under all fitted forms. One machine per OS (macOS hardware;
Linux x86_64 container), single model class, n=5, ARM64 unvalidated
(AVX2-only kernel), repetitive greedy workloads. On Linux the adaptive
controller is slower than static-Zlib (1.246×) though faster than compliant
static-SSD — cross-tier absolute ratios are storage-sensitive (a virtiofs
first attempt inflated all SSD-bound times ~2×; preserved on record).
SSD file-per-block+fsync dominates place cost. These bound external validity.

### 6. Reproducibility
research/FINAL_REPRODUCTION_GUIDE.md; `benchmarks/orchestrator.py validate`
checks frozen-tag integrity + add-only results; explorer regenerates from
artifacts. Frozen v1.0: commit 144094b, tag mosaic-v1.0. Linux notes:
CMake builds libq8.dylib (macOS) only — build libq8.so manually with
clang -O3 -mavx2 -mf16c -mfma -shared -fPIC (python3-regex required);
Session.close() — previously leaking ~377MB/Session of native ctx buffers
and OOM-killing multi-rep Linux runs — now frees both ctxs explicitly
(flat ~0.65GiB RSS post-fix; semantics unchanged).

### 7. Conclusion
Adaptive measured control wins where it should (shift, tight budgets,
lossless regime) and fails where reported (lossy transparency, INT8 cost
prediction). The negative results are part of the contribution.

### References (selected, verified in research/LITERATURE_REVIEW.md)
KVPR; MTDS; EVICPRESS; Stream2LLM; RDKV; plus 22 further verified works
(full list + matrix in research/LITERATURE_REVIEW.md, RELATED_WORK_MATRIX.md).

## Claims audit addendum (2026-12-14, DOC-02)

Every quantitative claim above was traced to its artifact during the
factory program; no number required correction:

| Claim | Source artifact |
|---|---|
| C1 0.80×, bootstrap CI [0.646, 0.952], n=5 | benchmarks/results/bootstrap_c1.json |
| Recompute 54–190× SSD, L≤2048, no crossover | Exp G/G2 (FINAL_BENCHMARK_REPORT; fresh EXP-02 repro 56–118×) |
| C7 FAIL: INT8 argmax 242/256 (94.5%); selective best 249/256 < 251 | exp_f_ppl_20261212_175541.json; exp_f_selective2_20261213_122126.json |
| C8 FAIL: INT8 MAPE 26.6% (+22.7% bias), three model forms | exp_j_20261212_180745.json + analysis_c8v2/v3 |
| 1.7B subset 83.7s vs 114.5s (n=1, labelled) | exp_17b_subset artifacts (ultimate-completion) |
| C2 v1.1-driver 0.999× (v1.0 1.233× FAIL preserved) | c2fix_ample_20261213_123634.json |
| C4 p95 0.44 ms/call | probe_c4_20261213_122726.json |
| C9 1.11× lossless-EST PASS / 2.15× any-policy FAIL | analysis_c9_c8v2.json (labelled estimates) |
| C10 0.753× N=2 tight | exp_i corrected rerun (EXPERIMENT_COMPLETION_MATRIX) |
| 5 named + 22 further references = 27 matrix rows | research/RELATED_WORK_MATRIX.md |

Fresh reproductions (2026-12-14, factory EXP-01/02/04/07): baseline oracle
16/16, crossover verdict reproduced, fault injection 6/6, llama.cpp demo
24/24 all arms (adaptive demoted 623). Workload-shift fresh reproduction
remains BLOCKED on run window (EXP-03/05); historical v2 stands.
SSD tier note: header+CRC32 means payload CRC32 (no header checksum);
header-field validation + restart recovery verified in AUD-01/AUD-02 fixes.

## Fresh-reproduction addendum (2026-12-15, EXP-03/03b + Linux — supersedes the EXP-03 BLOCKED line above)

Full preregistered workload-shift reproduction executed (5 repeats × 7
policies = 35 reps; gen 32/seq, quantum 8, budget ample 2× → tight 0.3× →
ample; thresholds unchanged). Code delta vs historical v2 = AUD fix series +
RES-01 cost-model calibration (documented; protocol/metrics identical).
All runs token-exact (320/320 per policy):

| Run | Adaptive median | vs static-SSD | Bootstrap 95% CI | vs INT8 (lossy) |
|---|---|---|---|---|
| Historical v2 (2026-12-12) | 3.334s | 0.804× | [0.646, 0.952] | 1.961× |
| EXP-03b macOS (278/242 tok) | 3.572s | 0.599× | [0.589, 0.674] | 2.774× |
| EXP-03 macOS (3336/2904 tok) | 35.398s | 0.592× | [0.473, 0.644] | 3.156× |
| EXP-03bn Linux native-fs | 6.134s | 0.557× | [0.543, 0.604] | 4.597× |
| EXP-03b Linux virtiofs (1st) | 12.445s | 0.571× | [0.430, 0.708] | 7.910× |

Artifacts: benchmarks/results/workload_shift_20261215_045733.* (EXP-03),
workload_exp03b_20261215_075426.* (macOS 03b), workload_linux_exp03bn_* /
workload_linux_exp03b_* (Linux, + run logs); figures
research/figures/exp03/{makespans,ratios,switch_phases,cross_platform}.png;
dashboard benchmarks/results/exp03_dashboard.html. Disclosures: EXP-03
first ran script-default prompt-repeat=24 (EXP-03b supplies the historical
prompt-repeat=2 like-for-like); first EXP-03 run overwrote 5 tracked
adaptive decision CSVs via shared default filenames — fresh copies kept as
*_exp03.csv, historicals restored pristine from git (EXP-03b/Linux used
dedicated prefixes); Linux virtiofs run preserved and superseded by the
native-fs rerun. C7/C8 preregistered FAILs unchanged; Linux large-prompt
workload and ARM64 remain unvalidated. Publication readiness still not
claimed; submission requires explicit author approval.

## Addendum (2026-12-15): lossy-selectivity maps + llama.cpp server slice

**Lossy selectivity investigation (negative result, Exp F protocol).** Per-layer
INT8 sensitivity (30 layers, one at a time): every layer alone costs 4-12 argmax
disagreements vs RAM (best 252/256, worst 244/256); only 5/30 layers pass the
98% leg alone, and combinations fail additively (safest five together: 245/256).
Token-range INT8 (oldest blocks only, all layers): cutoffs 256/512/1024/1536 give
246/247/247/244 — all fail. FP16 per-layer: 8/30 pass alone, combined 248/256.
Only trivial combinations pass (<=3% of KV). Conclusion: no tested granularity
(layer, token-range, INT8, FP16) yields usable C7-safe lossy headroom; quality-
gated lossy compression at these granularities is closed. C7 FAIL stands as
preregistered; the adaptive claim remains scoped to lossless tiers. Artifacts:
benchmarks/exp_layer_sensitivity.py, benchmarks/exp_correction_maps.py,
benchmarks/results/exp_layer_sensitivity_20261215_113803.*, exp_correction_maps_20261215_122244.*.

**llama.cpp server slice (Option B).** A threaded HTTP server over patched
libllama (custom front-end, not the upstream llama-server binary — labeled as
such): per-session backend/context pool, MOSAIC manages KV per request
(snapshot copy_out -> adaptive/SSD demote -> real page reclaim -> restore
copy_in -> continue). Verified over HTTP: sequential SSD/adaptive arms
token-exact vs unmanaged (1,803 blocks demoted adaptive, 22.3 MB offloaded/
restored, reclaim eviction); two concurrent adaptive requests on distinct
sessions both token-exact with genuine wall-clock overlap (6.8s vs 9.2s
sequential-managed sum); pooled reuse exact; graceful shutdown exits 0;
peak RSS 511 MB; 10/10 Python regression tests pass. Constraints honored:
F32 unified KV only (patch scope), one sequence per context, request-scoped
sessions. Upstream llama-server C++ integration (Option A) is follow-up work.
Artifacts: python/mosaic_server.py, benchmarks/test_llama_server.py,
benchmarks/results/llama_server_test_20261215_124948.json.

![Live pressure console during the server slice verification (50% external pressure, reclaim eviction, token-exact adaptive completion).](<../benchmarks/results/live_dashboard_console_20261215.png>)

**1.7B scale check (2026-12-15).** Full historical-config workload on
SmolLM2-1.7B Q8 (35 reps, all token-exact): adaptive median 11.638s vs
static-SSD 12.505s = 0.931x (paired bootstrap CI [0.895, 0.949]; all five
paired blocks <1.0). The C1 point criterion (<=0.90x) is NOT met at this
scale — decode compute share grows with model size and dilutes switch
savings. Vs static INT8 the gap narrows to 1.245x (CI [1.175, 1.258]).
Scale sensitivity is a finding, not a footnote: the 0.56-0.60x ratios are
135M-scale results. Artifact: workload_17b_full_20261215_140002.*.

**Groupwise INT8 kill-test (negative result).** Finer quantization groups along
kv_dim (g=192/64/32/16/8, whole-model, Exp F protocol) give argmax_vs_RAM
246/247/248/248/247 per 256 — all fail the 251 leg (ΔPPL ≤2% passes throughout;
argmax binds). Finer scales gain ≤2 tokens, so a groupwise codec change is not
justified; combined with per-layer, token-range, and FP16 maps, the lossy
path is closed at all tested granularities. Artifact:
benchmarks/exp_groupwise_int8_20261215_151214.*.

**Upstream llama-server integration (Option A).** The MOSAIC KV-accessor patch
now also builds into the upstream `llama-server` binary (tools/server,
LLAMA_BUILD_TOOLS=ON at 76f186d). An env-gated hook at the
DONE_PROMPT→GENERATING transition (decode-loop serialized) snapshots slot KV
via copy_out, demotes under libmosaic at a tight budget, evicts (reclaim with
zeroing fallback), and restores byte-exact via copy_in — fail-open on any
error. Verified over HTTP: hooked == vanilla sequential token-exact (1,814
blocks demoted); two concurrent hooked requests == vanilla-concurrent
token-exact under identical batching (vanilla-concurrent itself diverges from
sequential due to batched-decode numerics — documented, not hook-caused).
Upstream server reclaim reports 0 bytes (non-mmap KV buffer), so zeroing
fallback carries eviction there; F32 unified KV remains required. Patch:
research/llamacpp_server_mosaic_hook.patch; test:
benchmarks/test_llama_server_upstream.py; result:
benchmarks/results/llama_server_upstream_test_20261215_153835.json.
