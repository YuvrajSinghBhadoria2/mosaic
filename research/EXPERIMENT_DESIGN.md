# MOSAIC — Experimental Design

**Status:** design only. **No results are reported in this document.** Every numeric
value that is not a definition or a pass/fail threshold chosen below is labelled
`[ESTIMATE]` and must be replaced by a measured value from the actual GGUF
metadata / calibration runs before confirmatory runs begin. Thresholds are
pre-registered decision rules `[PRE-REGISTERED TARGET]`, not predictions of fact.

**System under test.** MOSAIC (Memory-Orchestrated System for Adaptive Inference
on CPUs): a per-KV-block controller layered on the Torchless AVX2 C engine.
Per block it chooses among **retain-RAM**, **compress** (lossy int8 quantisation /
lossless zlib), **offload-SSD**, and **recompute** (valid-prefix replay from
retained token ids). The controller is driven by a cost model predicting the
time of each alternative from measured/estimated parameters.

**Fixed testbed (verify and log at run time; do not assume):**

| Item | Specified value | How verified at run time |
|---|---|---|
| CPU | Intel i7-9750H, 6C/12T, AVX2+F16C+FMA | `sysctl machdep.cpu.brand_string`, `hw.ncpu` |
| RAM | 16 GiB | `sysctl hw.memsize` |
| GPU | none used | engine has no GPU path; log build flags |
| OS | macOS 26.x, APFS on NVMe SSD | `sw_vers`, `diskutil info` volume |
| Models | SmolLM2-135M, SmolLM2-1.7B, GGUF Q8_0 | file SHA-256 logged per run |
| Engine | Torchless AVX2 C, single-sequence per ctx, greedy decode | build hash (git rev / binary hash) logged |
| KV layout | flat float32 `[layers][cap][kv_dim]` | confirmed Phase 0 (see §7.1) |
| Threads | **4, fixed for all primary runs** | engine flag + thread count logged per run |

Workspace note: at design time `src/`, `include/`, `vendor/torchless/` contain
no source files. §7 therefore specifies a *required harness API semantics*;
Phase 0 (§8) maps each item to actual Torchless symbols. If a capability
(e.g. logit export, KV snapshot) does not exist, the affected claim is
downgraded in scope and recorded — never silently assumed.

### Derived quantities (definitions, compute from GGUF metadata Phase 0)

```
kv_bytes_per_token = n_layers × (kv_heads × head_dim_k + kv_heads × head_dim_v) × 4   [float32]
raw_block_bytes(B) = B × kv_bytes_per_token          (B = tokens per block; last block may be partial)
required_KV(len)   = len × kv_bytes_per_token
accounted_KV       = Σ retained raw bytes + Σ compressed-stored bytes (in RAM)
                     + 1 block decompression scratch + token-id bytes
allocated_buffer   = n_layers × cap × kv_dim × 4     (pre-allocated flat buffer; constant across baselines)
```

`accounted_KV` is the *treatment* (the budget MOSAIC must respect, §3.3);
`allocated_buffer` and OS RSS are *outcomes* reported separately, because the
flat pre-allocation is constant across policies and macOS RSS is distorted by
the memory compressor (§6).

Illustrative magnitudes `[ESTIMATE — replace from GGUF header: block_count,
embedding_length, attention.head_count_kv, key_length/value_length]`:
SmolLM2-135M ≈ 40–50 KiB/token (≈45 MB at 1024 tokens); SmolLM2-1.7B ≈
90–100 KiB/token (≈100 MB at 1024 tokens, ≈400 MB at 4096). Consequence that
drives the whole design: **real KV footprints are ≪16 GiB, so OS-level RAM
pressure would never trigger MOSAIC behaviour. All budgets below are therefore
imposed by software accounting as fractions of `required_KV`, not by filling
the machine's RAM.** Budget levels are stated as % of required KV at final
length so the protocol is invariant to the exact `[ESTIMATE]` values above.

---

## 1. Falsifiable hypotheses and pass/fail thresholds

### 1.1 Primary hypothesis (the claim MOSAIC stands or falls on)

> Under mid-inference shifts in available KV RAM budget, with two sequences
> interleaved, a per-block adaptive controller that picks retain / compress /
> offload / recompute using a measured cost model completes the workload
> **at least 10% faster (median end-to-end makespan) than the best single
> static policy** run under the identical budget trace, while never violating
> the accounted budget, while keeping lossless-path outputs identical to
> RAM-only, and while adding ≤2% controller overhead. In a *stable* workload
> it is **not worse than 5% slower than RAM-only** when the budget is ample
> (adaptivity must not tax the easy case).

If any conjunct fails under the rules below, the corresponding claim is
refuted *for this hardware/engine/model scope*. A result between PASS and
FAIL zones is reported as inconclusive/weak, not rounded up to a pass.

### 1.2 Claim table

| ID | Claim (measurable) | PASS `[PRE-REGISTERED TARGET]` | FAIL | Where tested |
|---|---|---|---|---|
| C1 | **Primary:** adaptive ≥10% faster than best budget-compliant static under workload shift (median makespan, Exp H) | median ratio ≤0.90 **and** bootstrap 95% CI upper bound <1.00 | median ratio ≥1.00, or CI includes ≥1.00 with median >0.90 (claim "≥10% benefit" unsupported) | H (primary, 135M), H-subset (1.7B) |
| C2 | Stable/ample non-inferiority vs RAM-only | median e2e ≤1.05× RAM-only, overhead ≤2% (C4) | median >1.05× RAM-only | A-ample, C |
| C3 | Stable/tight competitiveness: adaptive not worse than best compliant static when nothing shifts | median e2e ≤1.10× best static in each of A-tight, C-long-tight | >1.10× in any of these | A-tight, C |
| C4 | Overhead budget | controller wall+CPU time ≤2% of e2e **and** per-block-decision p95 ≤5 ms `[ESTIMATE threshold; the 2% rule binds]` | either exceeded in A/C/H primary runs | all, esp. A, H |
| C5 | Budget compliance | accounted KV ≤ budget + 1 block at ≥99% of decision points, never > budget + 2 blocks; zero dropped token ids | any run with accounted > budget + 2 blocks, or any token-id loss | B, H, I |
| C6 | Lossless correctness gate (retain / SSD / zlib / recompute / snapshot-restore) | argmax match = 100% vs RAM-only **and** logit max-diff ≤1e-3 `[PRE-REGISTERED TARGET]` on the correctness set (§4.3) | any argmax mismatch (investigate as bug; not averaged away) | Phase-0 gates, F, G, H |
| C7 | Lossy int8 *transparency* (only if int8 is claimed transparent; primary config in §1.3 excludes it) | argmax match ≥98% of tokens with int8 on all non-pinned blocks **and** fixed-text perplexity delta ≤+2.0% relative | either exceeded → int8 reclassified "lossy degraded mode", excluded from correctness-matched comparisons | F, correctness set |
| C8 | Cost-model accuracy on **held-out** configs | MAPE ≤20% recompute, ≤25% SSD read, ≤20% compress/decompress; bias within ±10%; predicted crossover L\* within factor 1.5× or ±128 tokens (whichever larger) of measured; cheapest-action agreement ≥80% | MAPE >30% on any primary op, or crossover error >2×, or agreement <70% | G, J |
| C9 | Oracle regret (secondary) | median e2e ≤1.15× ex-post oracle (§5.3) in H | >1.15× | H |
| C10 | Concurrency robustness (secondary) | 2 contexts, shared tight budget: adaptive makespan ≤1.00× best static, C5 holds | makespan > best static, or budget violation | I |

Estimates of achievable speed `[ESTIMATE, from FLOPs/memory bandwidth, not
measurements]`: 135M decode ≈50–140 tok/s at 4 threads (weights ≈135 MB read
per token); 1.7B decode <12 tok/s (≈1.7 GB/token). These only set repetition
budgets (§5.4); they are never reported as results.

### 1.3 Frozen primary configuration (declared before any confirmatory run)

- Primary adaptive config = **lossless actions only** (retain / zlib / SSD /
  recompute). Int8 appears only in ablation A8 and static baseline SC-int8.
  This makes C1 a correctness-matched comparison; C7 is then a separate claim
  about int8.
- Block size default 64 tokens (varied in D); pin policy logged verbatim
  (default assumption to confirm: current incomplete block always RAM-resident;
  any additional pinning must be declared, as it changes every budget).
- Cost-model parameters calibrated on the calibration split only, frozen
  (file hash logged), then evaluated untouched on held-out configs (J).

### 1.4 Hypotheses that are measurements, not directional bets

Exp G must *find* the retrieval-vs-recompute crossover, including the possible
outcome "no crossover in [0,4096]: retrieval dominates everywhere" (plausible:
`[ESTIMATE]` SSD read of ~45 KiB/token at ≥500 MB/s ≈0.1 ms/token vs prefill
replay ≥1 ms/token). A cost model that predicts a crossover where none exists
fails C8; the absence of a crossover does not by itself fail MOSAIC.

---

## 2. Experiment matrix A–J

Common rules for every cell: model file, prompt token-id file, greedy decode,
fixed generation length (EOS ignored for timing, logged), threads=4, same
binary, warmup run discarded, baseline order randomised per repeat block
(§3.4, §5). "Budget" always = accounted KV budget as % of `required_KV` at
final length (§3.3). Primary model SmolLM2-135M for A–J; 1.7B confirmatory
subset marked †.

| Exp | Question | Independent variables (levels) | Fixed / controlled | Primary metric(s) | Claims |
|---|---|---|---|---|---|
| **A** Stable low-memory | Cost of adaptivity when nothing changes | budget {100% (ample), 50%, 25%} constant whole run; policy {6 baselines} | prompt 512 tok, gen 128, block 64 | e2e, TTFT, ITL, overhead, accounted peak | C2,C3,C4,C5 |
| **B** Changing RAM pressure mid-inference | Response to a step change in one sequence | budget trace {100→25% at gen-token 64, 25→100%, 50→15%}; policy {adaptive, 4 statics} (RAM-only = reference, budget-exempt) | prompt 512, gen 128, block 64 | post-shift ITL transient, e2e, time-to-replan (tokens until accounted ≤ new budget), per-phase e2e split at shift | C1(support),C5 |
| **C** Short vs long context | Does benefit grow/shrink with length? | total len {128+64, 512+128, 2048+128, 4096+128 if cap allows}; budget {100%, 50%}; policy {adaptive, RAM-only, best-2 statics by A} | block 64 | e2e, TTFT, ITL by phase, tok/s | C2,C3 |
| **D** Block sizes | Fragmentation vs decision granularity | block tokens {16, 32, 64, 128, 256} × budget {50%, 25%}; policy {adaptive, static-SSD, static-recompute} | len 1024+128 | e2e, decision count & overhead, budget waste bytes, switch cost | C4,C5 |
| **E** SSD access patterns | What does an SSD block read actually cost on APFS? | tier {warm page-cache, cold-ish, direct-ish `F_NOCACHE`} × access {sequential, random order} × layout {single file `pread`, file-per-block} × block bytes {16/64/256-tok equiv.} | synthetic files of measured-KV size/content (captured KV, F) | read latency p50/p95 per op, effective MB/s, bytes r/w | C8 inputs |
| **F** Compression configs | Ratio/time/correctness of each codec on real KV | {none, int8 per-vector, int8 group-64 `[scheme must match MOSAIC log]`, zlib-1, zlib-6, int8+zlib-1} on captured KV traces | prompts 512/1024 (135M), snapshots at gen {0,64,128} | ratio, compress/decompress ms/MB, in-engine continuation correctness + PPL delta (int8) | C6,C7,C8 |
| **G** Retrieval vs recompute crossover | At what prefix length L does replay beat retrieval? | L ∈ {0,16,32,64,128,256,512,1024,2048,4096≤cap} × method {SSD warm, SSD direct-ish, SSD+zlib, int8 dequant from RAM, recompute replay} | 135M primary; 1.7B subset L≤1024† | time vs L per method (fit linear), measured crossover L\*, logit diff per method | C6,C8 |
| **H** Workload shifts, interleaved (**key experiment**, §7) | Does adaptivity pay when *both* sequences and budget change? | policy {6 baselines} × budget trace {constant-high, high→low→high, constant-low} | 2 seqs × (1024 prompt + 128 gen), quantum 16 tok | **makespan (primary)**, per-seq e2e, switch cost breakdown, post-switch ITL, budget violations | **C1**,C4,C5,C6,C9 |
| **I** Concurrent requests | Behaviour as context count grows within hardware limits | contexts {1,2,4} (in-process time-sliced, §2-I note), shared budget {100%, 50% of combined required} | per-seq prompt 512 + gen 64, round-robin quantum 8 tok | makespan, per-seq e2e/TTFT inflation vs N=1, switch cost, violations | C10 |
| **J** Cost-model prediction accuracy | Does the model predict held-out costs and pick the measured-cheapest action? | held-out grid = odd L values of G + unseen block sizes {48, 96} + unseen budgets; calibration = even L values, frozen before J | params frozen + hashed | MAPE/bias per op, crossover error, action-agreement rate | C8 |

**§2-I note (honesty constraint).** The engine is single-sequence per ctx.
Exp I's primary mode is therefore *in-process simulated concurrency*: N≥2
contexts in one process, token-quantum round-robin, total threads still 4.
This measures MOSAIC's per-context switching/accounting behaviour under a
shared budget — it does **not** measure true parallel decode throughput.
A multi-process variant (one process per ctx) is exploratory only, must log
that 4 threads × N processes oversubscribes the CPU, and results are reported
under that label.

**Exp B transient definitions.** `time-to-replan` = tokens generated between
budget step and first ≤budget accounted state. Phase-split e2e = wall time of
generations before/after the shift token, so a policy tuned for phase 1
failing in phase 2 is visible separately from its total.

---

## 3. Baselines and confound controls

### 3.1 Baselines (identical model/prompt/seeds/measurement for all)

| Baseline | Policy (all non-pinned blocks) | Budget-compliant? | Correctness class |
|---|---|---|---|
| RAM-only | retain everything; snapshot buffers also RAM | No (reference upper bound; used for C2 and as correctness oracle) | exact |
| Static eviction (LRU drop + recompute) | drop LRU blocks beyond budget, keep token ids; on resume replay valid prefix (§3.2) | Yes | exact if replay valid |
| Static compression SC-zlib | zlib-compress all blocks beyond budget, decompress on demand | Yes | exact (lossless) |
| Static compression SC-int8 | int8-quantise all beyond budget (secondary, reported separately, never pooled with lossless) | Yes | lossy (C7) |
| Static SSD | offload all beyond budget to single snapshot file, `pread` on demand | Yes | exact |
| Static recompute | drop all beyond budget (retain token ids only), replay on demand | Yes | exact if replay valid |
| **Adaptive (MOSAIC)** | per-block choice by frozen cost model | Yes | exact in primary config (§1.3) |

For C1/C3, "best static" = minimum median makespan/e2e over the
budget-compliant lossless statics *in the same experiment*, chosen by the
pre-registered rule, not cherry-picked per repeat.

### 3.2 Valid-prefix replay (correctness-critical definition)

K/V for token *t* at layer *ℓ* depends on tokens <*t* through earlier layers.
Therefore recomputing an isolated middle block without its prefix is **not**
valid. Recompute of any dropped block means: restore the retained contiguous
prefix, then replay token ids from the last retained token through the end of
the highest dropped block needed, using the engine's own prefill path.
Policies/harnesses must log replay range per invocation. Exp F/G/H correctness
gates (C6) exist specifically to catch invalid replay.

### 3.3 Budget enforcement (accounting, not OS limits)

macOS has no per-process RAM cgroup. The treatment is software accounting:
before each resume/decode quantum the policy must leave `accounted_KV ≤ budget`.
Sampler also records accounted KV at every block decision point (for C5 %).
OS-level memory pressure is never the mechanism, and RSS is never the budget
variable (§6).

### 3.4 Confound controls (all experiments)

- **Identity:** same binary hash, model SHA-256, prompt token-id files
  (SHA-256 logged), block size/pin policy per cell, greedy decode, fixed gen
  length, threads=4. The only intended difference between baselines is the
  block-action policy.
- **Order/thermal drift:** baselines interleaved in randomised order within
  each repeat block (seed = 1000+block index, logged); never "all A, then
  all B". ≥20–30 s idle cooldown between long 1.7B runs `[ESTIMATE interval]`.
- **Warmup:** 1 discarded warmup run per config per session (weight page-in,
  allocator steady state). Warm page-cache tier (E) re-warms explicitly per
  its protocol instead.
- **Background load:** pre-run check — if 1-min load average >4 `[PRE-REGISTERED
  delay rule]` or `vm.swapusage` is actively growing, wait and re-check; log
  `uptime`, `vm_stat`, `sysctl vm.swapusage`, battery % (mains required),
  and run under `caffeinate` to prevent sleep. Runs flagged by the §5.5 rule
  are kept and reported in a sensitivity analysis.
- **Seeds:** greedy decoding has no sampling seed; "seed" = prompt-set id +
  budget-trace/order seed. Any randomised element (order, interleaving) uses
  logged seeds. Prompts are fixed token-id files created once in Phase 0 from
  a fixed text source (hash logged), sliced at fixed offsets — not re-tokenised
  per run.

---

## 4. Metrics — definitions and measurement rules

All timestamps from one monotonic source (`clock_gettime(CLOCK_MONOTONIC_RAW)`
or `mach_absolute_time` converted), recorded per token and per I/O/compression
operation into the run CSV (§7.6). No metric is derived from sampling a
neighbouring process.

| Metric | Definition |
|---|---|
| TTFT | t(first generated token emitted) − t(prefill start). Prompt length is part of it; always reported with prompt length. |
| ITL | per-token differences after the first token; report median and p95 over decode phase; post-switch ITL (first 3 tokens after a switch/shift) reported separately. |
| tok/s (decode) | gen_tokens / decode span (first→last token). Reported separately from e2e tok/s = (prompt+gen)/e2e. Never mix the two. |
| E2E latency | t(prefill start) → t(last token + policy flush). For H/I: per-seq e2e (first start→own last token, includes queueing for the other seq) **and** makespan (first start→all done). |
| RAM accounted | formula §0, sampled at every decision point; report peak, mean, and % of samples > budget (C5). |
| RAM RSS | **peak** via `getrusage(RUSAGE_SELF).ru_maxrss` at exit (macOS: bytes); sampled RSS (`proc_pidinfo`/`ps -o rss`, 10 Hz) as secondary curve `[ESTIMATE rate]`. Plus `vm_stat` compressor pages before/after (§6). |
| SSD bytes r/w | MOSAIC/harness counters around each `pread`/`pwrite` + stored-file sizes (primary). System-wide `iostat -d` delta as sanity check only (background noise). |
| I/O latency | per-op wall time around the read syscall alone (pure read), and read+decompress/dequant separately; report p50/p95 by tier/pattern (E). |
| Compression | ratio = stored bytes / raw f32 bytes per block; compress & decompress time (ms and ms/MB) per codec (F). |
| Recompute time | replay start → valid-KV state, with tokens replayed logged (G, §3.2). |
| CPU% | `(ru_utime+ru_stime)/wall` ×100, stated as **% of one core** (400% ≈ 4 threads saturated) and % of machine (÷12 logical). Both numbers, labelled. |
| Decision overhead | controller wall time between decision-point timestamps + controller CPU accumulator; total / e2e (C4), per-decision median/p95, decisions count. |
| Prediction error | MAPE = mean(|pred−actual|/actual)·100 and signed bias, per operation, on held-out cells only (J); cheapest-action agreement = fraction of cells where model's argmin = measured argmin. |
| Output correctness | argmax match vs RAM-only trace (per token, exact files compared); logit max-diff = max over steps of max\|Δlogit\| (requires logit export — Phase-0 capability check); fixed-text perplexity delta for lossy (§4.3). |

### 4.1 What "time" excludes

Process start, model loading, and tokenisation are excluded from TTFT/e2e
(measured separately as startup overhead, reported once per model). Snapshot
serialisation at a switch is **included** (it is part of H's makespan).

### 4.2 SSD tier protocols (Exp E — macOS-honest labels)

- **Warm:** read the block/file twice; time the second read.
- **Direct-ish:** fd flagged `F_NOCACHE` via `fcntl` (macOS has no `O_DIRECT`);
  this bypasses the page cache for reads and is the closest available proxy
  for device reads. Labelled "direct-ish", never "direct".
- **Cold-ish:** fresh file copies never previously read + `fsync`, then
  `F_NOCACHE` read. True cache eviction (`purge`) needs sudo and is used only
  if pre-approved for the session; if unavailable, the tier is reported as
  cold-ish only. APFS copy-on-write/clones can share blocks between copies —
  each cold rep uses a newly written file and writes are counted separately.
  Never claim a true-cold APFS number without an eviction mechanism (§6).

### 4.3 Correctness set and perplexity delta

- **Correctness set (C6/C7):** ≥3 fixed prompts × 128 greedy tokens each,
  per path {retain, SSD, zlib, recompute, snapshot/restore (H), int8}. RAM-only
  trace (token ids + logits if available) is the oracle, generated once and
  hashed. Any lossless argmax mismatch = gate failure.
- **Perplexity delta (C7):** teacher-forced scoring of a fixed held-out text
  (2048 token ids, disjoint from prompts, hash logged): score tokens 0–1791
  normally, apply int8 round-trip to all non-pinned KV blocks, score the final
  256 tokens; ΔPPL = PPL_int8/PPL_RAM − 1 on that final span (same span both
  arms). `[Implementations with no teacher-forced scoring path must declare
  this metric unavailable Phase 0 rather than substituting generation.]`

---

## 5. Ablations and statistics plan

### 5.1 Ablations (each vs full adaptive, on H primary + A-tight)

| ID | Ablation | Isolates |
|---|---|---|
| A1 | Controller off, actions forced static (each static as its own arm) | value of choosing at all |
| A2 | Cost model replaced by LRU heuristic (same action set) | value of the *model* vs adaptivity per se |
| A3a/b/c | Disable one action class: no-compress / no-SSD / no-recompute | marginal value of each tier |
| A4 | Pinning off (current block pageable like others) | pin policy contribution + per-token restore cost |
| A5 | Block size sweep (= Exp D) | granularity trade-off |
| A6 | Decision frequency: every block vs every 8 blocks | overhead vs responsiveness |
| A7 | Cost params frozen (primary) vs online recalibration | drift robustness (exploratory) |
| A8 | Int8 enabled as a choosable action | lossy tier's speed/quality trade (C7-gated) |

### 5.2 Repetitions, estimators, intervals

- **Floor: ≥5 repeats per cell; target 7** for primary endpoints (H 135M,
  A, C-long). 1.7B confirmatory: ≥5 for A-ample/A-tight and reduced-H.
  Microbenchmarks (E warm/direct-ish, F, G): ≥10 timed reps after warmup;
  cold-ish SSD ≥5 fresh-file reps.
- Report **median + IQR** as primary (robust to thermal outliers), plus
  mean±SD, min–max, and n in every table. Variability is a result, not noise
  to hide: any cell with IQR/median >20% `[flag rule]` gets a comment (thermal?
  cache tier? background?) and a repeat-block if the cause is environmental.
- **Ratio CI:** bootstrap 95% CI for ratio-of-medians (10,000 resamples,
  fixed seed) for C1/C2/C3 verdicts. Paired-by-repeat-block Wilcoxon signed-rank
  as secondary (repeat blocks contain all baselines, §3.4). Effect sizes
  reported alongside any p-value; Holm correction if families of p-values are
  reported. The single pre-declared primary endpoint is H-135M makespan (C1);
  everything else is secondary/exploratory.

### 5.3 Oracle construction (C9)

Ex-post oracle for H = per-phase best measured static (phase = budget segment),
i.e. the makespan of a controller that switched statics exactly at phase
boundaries with free switching. A per-block greedy oracle (sum of measured
cheapest action per block from G/F/E timings) is reported as a second,
optimistic bound `[labelled optimistic: ignores interaction effects]`.

### 5.4 Runtime budget `[ESTIMATE]`

135M: a 512+128 run ≈10–30 s `[ESTIMATE]`; full A–J matrix at n=7 is hours,
1.7B long-context cells dominate (2048-context prefill+decode ≈ minutes).
If the budget forces cuts, cut *cells* (drop secondary levels), never repeats
below 5 on primary cells, and record the cut in the results report.

### 5.5 No cherry-picking / invalid-run rule

All cells in §2 are reported, including failures. A run may be flagged invalid
only by the pre-registered environmental rule (swap growth >100 MB during run,
load-average spike logged at >8, crash, or accounted-budget violation caused
by harness bug) — flagged runs are listed with reason, rerun, and included in
a sensitivity appendix. **No run is deleted because it was slow.** Analysis
scripts and the frozen cost-model file are versioned with the results.

---

## 6. Threats to validity specific to macOS (and mitigations)

| Threat | Mechanism | Mitigation in this design |
|---|---|---|
| No performance counters | Intel PMU/`perf` unavailable without kernel extensions/SIP changes; `powermetrics` needs sudo and gives package aggregates | Claims rest only on wall time, `getrusage`, and harness counters. No cache-miss/branch claims. CPU% via rusage (§4). |
| APFS page cache | Reads silently served from RAM; "SSD read" numbers become memory reads; copies may be APFS clones sharing blocks | Explicit tiers (§4.2): warm vs `F_NOCACHE` direct-ish vs cold-ish. Tier is part of every SSD number's label. Cost model gets separate parameters per tier (J). |
| APFS semantics | Copy-on-write, no `O_DIRECT`, small-file inode overhead distorts file-per-block layouts | Primary layout = single snapshot file + `pread` at offsets; file-per-block only as E secondary. fsync before cold reads. |
| Memory compressor + swap | macOS compresses "inactive" RAM pages; RSS under-reports footprint, accounted bytes overstate physical bytes; swap I/O can masquerade as SSD offload | Budget is accounted-KV (§3.3), never RSS. Log `vm_stat` (Pages occupied by compressor, Pageins/outs) + `vm.swapusage` before/after each run; flag runs with swap growth (§5.5). |
| Thermal / frequency scaling | 9750H throttles under sustained load; no user-space thermal API | Randomised interleaved order, cooldowns, warmup discard, median/IQR, session/block reporting (§3.4, §5.2). `caffeinate` + mains power; no frequency claims. |
| Background daemons | Spotlight (mds), Time Machine, updates can contend for SSD/CPU | Pre-run load check + logged `uptime`/`vm_stat`; suggest excluding the workspace from Spotlight indexing before sessions; delay rule §3.4. |
| Thread scheduling | No CPU-affinity guarantee user-space; 4 threads ≠ 4 fixed cores | Thread count verified, total CPU% reported; results stated as "4 threads on this OS", not pinning claims. Sensitivity to thread count is exploratory only (threads fixed=4 primary). |
| Clock/timebase | Wall-clock NTP jumps | Monotonic raw clock only (§4). |
| Single-engine scope | Torchless-specific kernels/scheduling; results may not transfer to llama.cpp etc. | Scope limited to this engine/hardware in all claims; 1.7B subset tests model generality only. |

---

## 7. Concrete protocol — Exp H (workload-shift, key experiment)

Executable with a single-sequence-per-ctx engine by **snapshot/restore between
contexts**. Everything below is harness-level; MOSAIC policies plug into the
same harness so baselines and adaptive share the switching machinery byte-for-byte.

### 7.1 Phase-0 capability gates (must pass before any H timing)

Map/confirm against actual Torchless symbols (names below are required
*semantics*, not claimed symbol names):

1. `create_ctx(model, cap, threads=4)`, `destroy_ctx` — 2 ctxs pre-created and
   reused for all switches (model-load cost excluded from makespan; per-ctx
   weight duplication, if any, logged and counted in RSS but not KV budget).
2. `prefill(ctx, token_ids, len)` and `decode_step_greedy(ctx) → (token, logits?)`.
   If logits are not exportable, C6 degrades to argmax-only — declared in results.
3. KV access: pointer/length/position getters and setters for the flat
   `[layers][cap][kv_dim]` buffer (partial-length validity: only first `len`
   token slots per layer are live).
4. `snapshot(ctx) → {kv_bytes[0..len], token_ids[0..len], len, config_hash}`
   and `restore(ctx, snapshot)` setting position = len.
5. `replay_prefix(ctx, token_ids, upto)` = prefill path over a token range
   into the restored ctx (§3.2).
6. Gates: snapshot→restore round-trip, zlib round-trip, and recompute-replay
   must each reproduce RAM-only argmax on a 128-token test (C6). **If a gate
   fails, H timing is invalid until fixed** — this is a falsification of the
   implementation, recorded as such.

### 7.2 Workload

- Sequences: PA and PB, each **1024 prompt tokens + 128 generated**, disjoint
  fixed token-id files (Phase-0 artefacts, hashed). 135M primary; 1.7B
  confirmatory subset: prompt 512 + gen 64, quantum 16 (runtime `[ESTIMATE]`).
- Interleaving quantum **Q=16 tokens**: A×16, B×16, A×16, … (8 quanta each).
  A "switch" = snapshot outgoing ctx → policy applies block actions under the
  *current phase budget* → restore incoming ctx → first token.
- Budget traces (fractions of combined `required_KV` at final length
  2×1152 tokens; convert to bytes from Phase-0 metadata):
  - **H-high (control):** 100% constant.
  - **H-shift (key):** quanta 1–4: 100% → quanta 5–6: **35%** → quanta 7–8: 100%.
    (Shift occurs mid-inference for both sequences, not at a boundary.)
  - **H-low (control):** 35% constant.
  Feasibility check at setup: budget_low ≥ pinned + 1 block per sequence,
  else the cell is infeasible and 35% is raised to the feasible level
  (logged) — never silently.

### 7.3 Per-switch procedure (identical harness for every policy)

1. Generate Q tokens in current ctx, timestamping each token (ITL stream).
2. Snapshot current KV + token ids (time it; bytes = len×kv_bytes_per_token).
3. Policy transforms the snapshot's blocks under budget_phase:
   counts of blocks → {retain, int8, zlib, SSD, drop-for-recompute} logged;
   `accounted_KV` recomputed and **asserted ≤ budget + 1 block** (violation
   logged, run flagged per C5).
4. Restore the *other* ctx from its stored snapshot under the same budget
   (its blocks may need SSD read / decompress / dequant / prefix replay —
   each timed separately, bytes counted, tokens replayed logged).
5. Resume decoding; first-3-token ITL after switch recorded as post-switch
   ITL. Compare every generated token (and logits if available) against the
   RAM-only oracle trace for that sequence position (C6 in situ).
6. Write one switch record (§7.6) to the run CSV.

Static baselines differ only at step 3/4 policy: RAM-only keeps all snapshots
in RAM buffers (budget-exempt reference); SSD writes every non-pinned block to
the per-sequence snapshot file; SC-zlib/SC-int8 compress; recompute/LRU-drop
carry token ids + retained prefix only and pay replay at step 4.

### 7.4 Measured per switch (summary)

`switch_wall_total`, snapshot serialize time+bytes, decision time + per-action
block counts, restore time split into {SSD read, decompress/dequant, recompute
replay (tokens+time), pure copy}, accounted KV before/after, RSS sample
(10 Hz sampler), post-switch ITL[0..2], argmax/logit diff vs oracle.
Aggregates feeding C1: **makespan** (primary), per-seq e2e, total switch time,
total replay tokens/time, SSD bytes r/w.

### 7.5 Repetition and ordering

n=7 repeat blocks (135M); each block runs all 6 policies × {H-shift} plus
adaptive/RAM-only on {H-high, H-low} controls, order randomised per block
(seed logged), cooldown between runs. 1.7B: n=5, H-shift + H-high only.

### 7.6 Run-log schema (one CSV row per token/op/switch + one JSON/run metadata)

Run metadata JSON: run_id, date, exp, model+SHA, binary hash, prompt-file
hashes, policy+config hash, cost-model file hash, budget trace, block size,
pin policy, threads (verified), budget bytes, host/load/swap snapshots.
Event CSV: `run_id, t_mono_ns, event{token|switch|io|compress|replay|decide},
seq_id, pos, bytes, dur_ns, accounted_kv, action_counts, argmax_ok, logit_maxdiff`.

---

## 8. Execution order and go/no-go gates

1. **Phase 0 — harness & gates:** GGUF metadata → exact KV byte budgets;
   capability map (§7.1); corpus/prompt/oracle-trace creation; C6 round-trip
   gates. *No-go if snapshot/replay correctness fails.*
2. **Phase 1 — calibration microbenchmarks:** E, F, G (calibration split);
   freeze cost model (hash). *No-go for J/H claims if C8 calibration MAPE >30%.*
3. **Phase 2 — main:** A, B, C, D on 135M.
4. **Phase 3 — key:** H (135M), ablations §5.1 on H/A-tight.
5. **Phase 4 — held-out validation:** J (untouched configs), I.
6. **Phase 5 — confirmatory:** 1.7B subset (A, C-long, G≤1024, H-reduced)†.

Each phase's results report lists **every** cell run, flagged runs (§5.5), and
which C-claims passed/failed/inconclusive — including null results (e.g. no
crossover in G, int8 failing C7).

---

## 9. Summary of falsification criteria

MOSAIC's central claim (§1.1) is **refuted** if, in Exp H on SmolLM2-135M:
adaptive median makespan is not ≥10% better than the best budget-compliant
static (C1 fail), **or** it violates the accounted budget (C5), **or** any
lossless path diverges from RAM-only (C6), **or** controller overhead exceeds
2% (C4). It is **weakened to "no benefit when stable"** if C2/C3 fail.
The cost-model mechanism claim is refuted if held-out MAPE exceeds 30% or the
predicted crossover is >2× off (C8). Int8-as-transparent is refuted, and int8
demoted to an explicitly lossy mode, if C7 fails. A null crossover in G
(retrieval always wins) refutes any model that predicts one, but not MOSAIC
itself — provided the frozen model, once calibrated on measured G data,
predicts that null correctly on held-out lengths (J).
