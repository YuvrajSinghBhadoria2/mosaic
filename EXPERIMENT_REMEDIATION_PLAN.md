# MOSAIC — Experiment Remediation Plan

Source of truth: `research/EXPERIMENT_DESIGN.md` (preregistration, read in
full) + `FINAL_RESEARCH_AUDIT.md`. Nothing below invents new definitions;
where hardware/time forces a deviation it is stated here **before** running
and recorded again in results. Old raw results are never modified; all new
runs write new files under `benchmarks/results/` with distinct prefixes.

## Global protocol (preregistered, applies to all runs below)
- Threads=4, greedy, SmolLM2-135M Q8_0 primary (sha256 logged), same binary.
- Budgets = accounted KV as % of `required_KV` at final length (§3.3/§0):
  accounted = retained raw + compressed-stored + token ids (flat ctx buffer
  excluded by design §0). Block default 64 tokens (§1.3) for A/B/C/D/H/I/J.
- Repeats: floor 5/cell primary, target 7 (§5.2); microbenchmarks (E/F/G)
  ≥10 reps warm/direct, ≥5 cold. Randomised order per repeat block,
  seed logged (§3.4). Warmup discarded. Median+IQR primary.
- Ratio CI (§5.2): bootstrap 95% CI for **ratio-of-medians**, 10,000
  resamples, fixed seed; Wilcoxon signed-rank (paired by repeat block) secondary.
- Pin policy (§1.3): current incomplete block always RAM-resident (in ctx
  window); all completed blocks pageable. Logged per run.
- Primary adaptive config (§1.3): lossless only (retain/zlib/SSD/recompute);
  INT8 only as static baseline SC-int8 / ablation / C7 arm.

## Phase 2 — Bootstrap CI for C1 (existing H v2 raw data)
- Input: `workload_shift_v2_20261212_170718.csv` (untouched), paired by
  repeat index (repeat blocks contained all policies, order randomised §3.4).
- Method (documented in script): paired-block bootstrap — resample the 5
  repeat indices with replacement (seed 20261212, 10,000 draws), statistic =
  median(adaptive)/median(SSD) per draw (ratio-of-medians per §5.2);
  percentile 95% CI. Sensitivity: unpaired bootstrap + exact Wilcoxon
  signed-rank on paired differences (n=5).
- Acceptance: C1 formal PASS iff bootstrap upper <1.00 (plus median ≤0.90,
  already 0.804). If upper ≥1.00, C1 is reported FAIL-as-preregistered.
- Output: `benchmarks/results/bootstrap_c1.json` (new file).

## Phase 3a — INT8 perplexity, C7 (Exp F leg, §4.3 exact method)
- Dataset (documented, reproducible): **Project Gutenberg #1342, "Pride and
  Prejudice"** (`https://www.gutenberg.org/files/1342/1342-0.txt`), downloaded
  by script, SHA-256 logged in output JSON. Tokenized with the model's own
  GGUF tokenizer; first 2048 token ids taken (disjoint from PARA prompts —
  different source text entirely, no overlap by construction).
- Method (§4.3 verbatim): teacher-forced scoring tokens 0–1791 normally;
  apply INT8 round-trip (snapshot all non-pinned blocks → INT8 demote →
  materialize dequantized into ctx) to the prefix; score final 256 tokens
  under INT8-perturbed prefix vs RAM prefix. ΔPPL = PPL_int8/PPL_RAM − 1 on
  the identical span. Secondary arms: FP16 round-trip, Zlib/SSD (exactness
  control, must be Δ=0), argmax agreement on final span.
- Acceptance (C7): ΔPPL ≤ +2.0% **and** argmax ≥98% on the scored span →
  INT8 "transparent"; else lossy-degraded (expected honest outcome recorded either way).
- Output: `benchmarks/results/exp_f_ppl_*.{csv,json}`. Deterministic
  (teacher forcing, greedy engine) — run twice, assert identical ΔPPL.

## Phase 3b — Exp J held-out MAPE, C8 (§2-J, §4 prediction-error def)
- Calibration split: even L ∈ {64, 256, 1024} (Exp G methods: SSD-warm read,
  SSD+zlib restore, INT8 dequant, FP16 dequant, recompute replay/token).
  Fit per-op models `time ≈ a·bytes (+ c·n_blocks for file ops)`; freeze
  params to JSON + SHA-256 **before** held-out measurement (script order enforces).
- Held-out: odd L ∈ {128, 512, 2048} + block sizes {48, 96} tokens (same total
  bytes) + SSD direct-ish (F_NOCACHE) arm as unseen tier variant.
- Metrics (§4): MAPE + signed bias per op; cheapest-action agreement
  (model argmin vs measured argmin per prefix length); crossover prediction:
  from calibrated linear rates, predicted L* or "no crossover" vs measured.
- Acceptance (C8): MAPE ≤20% recompute / ≤25% SSD read / ≤20% compress-decompress,
  bias ±10%, agreement ≥80%; FAIL if any MAPE >30% or agreement <70%.
- Output: `benchmarks/results/exp_j_*.json` (+ frozen params file hashed inside).

## Phase 4a — Exp E (SSD access patterns, §4.2 tiers, captured KV bytes)
- Factorial: tier {warm (2nd read), direct-ish `F_NOCACHE`, cold-ish (fresh
  fsync'd file + F_NOCACHE)} × access {sequential, random} × layout
  {single-file `pread`, file-per-block} × block-bytes {16,64,256 tok-equiv
  = 0.74MB / 2.95MB / 11.8MB fp32 KV}.
- Content: real captured KV bytes from a 1024-token 135M decode (script captures once).
- ≥10 reps warm/direct, ≥5 cold (§5.2). Metrics: per-op p50/p95, MB/s, bytes.
- Note: MOSAIC tier itself is file-per-block; single-file arm is a syscall-level
  comparator in the harness (labelled). No `purge`/sudo cold claim (§4.2).
- Output: `benchmarks/results/exp_e_*.csv/json`.

## Phase 4b — Exp A (stable, §2-A): budgets {100%,50%,25%} × policies
{ram_only, adaptive, static_ssd, static_int8, static_zlib, static_fp16}
(+static_recompute blocked, see below), prompt 512 tok, gen 128, block 64.
Single-sequence tiered decode (new driver path §3.3: policy leaves
accounted ≤ budget before each quantum; prefix materialized per step).
Metrics: e2e, TTFT, ITL median/p95, accounted peak + %samples>budget (C5),
logit max-diff vs RAM (C6 leg), match. Claims C2 (100%), C3 (25/50%), C4, C5.
- **Blocked cell:** static_recompute / LRU-drop at gen128 requires per-step
  prefix replay (§3.2): Σ ≈ 640²/2 token-steps × ~12ms ≈ 40+ min/run —
  infeasible ×15 cells. Run gen=16 reduced cell (documented deviation,
  labelled, not pooled) + ship full script for external hardware.

## Phase 4c — Exp B (mid-inference pressure step, §2-B)
- Primary trace 100%→25% at gen-token 64 (other traces {25→100, 50→15}
  script-supported; run if time, else documented cut per §5.4).
- Policies {adaptive, static_ssd, static_int8, static_zlib, ram_ref},
  prompt 512, gen 128, block 64, reps 5.
- Metrics (§2-B): phase-split e2e (pre/post shift token), post-shift ITL
  (first 3 tokens after shift + median over post-shift), **time-to-replan**
  (tokens from step until accounted ≤ new budget — sampled every step).

## Phase 4d — Exp C (lengths, §2-C)
- Lengths {128+64, 512+128, 2048+128} (4096+128 exceeds ctx cap 4096 →
  documented infeasible here; script supports cap≥4224 externally).
- Budgets {100%,50%}; policies {adaptive, ram_only, static_ssd, static_int8}
  (best-2 statics by A are SSD/INT8-class; final selection logged from A results).
- 2048-cell SSD/adaptive per-step restore ≈ minutes/run → reps 5 for
  ≤512 cells; 2048 cell reps 3 with §5.4 deviation logged (never pooled silently).

## Phase 4e — Exp I (concurrency, §2-I time-sliced note)
- Contexts {1,2,4} in-process round-robin quantum 8, shared budget
  {100%,50%} of combined required; per-seq prompt 512 + gen 64.
- Policies {adaptive, static_ssd} + ram_only inflation reference.
- Metrics: makespan, per-seq e2e inflation vs N=1, switch totals, C10 verdict
  (adaptive ≤1.00× best static at N=2 tight + C5).

## Phase 4f — Exp H expansion + G expansion (where hardware permits)
- H: design scale prompts ~1024 tok (PARA×8 = 1112/968 actual, logged),
  gen 128, quantum 16, block 64; traces {constant-high 100%, constant-low 35%}
  added (shift trace = existing v2 at smaller scale; rerun shift at new scale
  if time permits — priority order: constant-low, constant-high, shift).
  Policies {adaptive, static_ssd, static_int8, ram_only} (zlib/fp16/recompute
  covered at previous scale; recompute arm infeasible at this scale — replay
  ~50MB prefix ×16 switches ≈ 10+ min/run, documented).
  Reps 5 (primary). New bootstrap CI computed over combined shift-trace cells if rerun.
- G: add L=2048 (+4096 if cap raised; replay ~2×1024 cost ≈ 35–70s/iter —
  iters=2 for L≥2048 documented), methods + SSD direct-ish arm, per-method
  logit max-diff vs RAM (C6 leg). New file `exp_g2_*`, old crossover untouched.

## Phase 5 — Documentation fixes (no raw-result edits)
- `BENCHMARK_RESULTS.md`: correct L=64 cell (0.009138), "~92%"→~90.2%,
  C8 threshold wording, add remediation results sections (new measurements only).
- `research/PAPER_DRAFT.md`: write §2 from LITERATURE_REVIEW §16–17, complete
  §8, qualify per-step tax + decision-compute as unmeasured hypotheses,
  insert bootstrap verdict, PPL/MAPE outcomes, A/B/C/E/I/J results.
- Update `FINAL_RESEARCH_AUDIT.md` with addendum (new evidence per changed status).

## Phase 6 — Final verification
- Rebuild Release + ASan, run tests; raw-data consistency recheck script over
  all results; update `PROJECT_STATUS.md`, `EXECUTION_LOG.md`, `TODO.md`.
