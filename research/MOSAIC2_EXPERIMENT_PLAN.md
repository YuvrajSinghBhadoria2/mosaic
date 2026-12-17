# MOSAIC 2.0 Experiment Plan — Predictive vs. Reactive Controller

**Status:** Preregistration draft for freeze before any confirmatory run.
**Date drafted:** 2026-12-17
**Applies to:** MOSAIC 2.0 predictive KV management (Gap Audit milestones 3–4)
**Primary platform:** 2017 Intel i7 MacBook, 6C/12T, 16 GB RAM, macOS, AVX2, CPU-only

> **No results are reported in this document.** Every numeric value below is either (a) a prior published v1/demo measurement cited as context, (b) a **preregistered threshold** fixed for the pass/fail decision, or (c) a clearly labelled feasibility estimate to be replaced by pilot measurements. Thresholds must not be relaxed after confirmatory data are seen. A negative or inconclusive outcome under this protocol is a publishable result.

Freeze record (complete before pilot-confirmatory runs):

| Item | Value at freeze |
|---|---|
| Protocol commit hash | `git commit containing this freeze record (research/mosaic-software-factory)` |
| Config hash (trace + thresholds + seeds + arm parameters) | `4fc8420827c0b5e1f6f1c342a2db5f102a663c4ea07ba256442926c7d4d8dfc4` (w_I=1.0,w_B=0.75,glide=full,boost=+0.15@p>=0.3,H=8,thresholds per §6, n_blocks=9) |
| Trace manifest hash | `7754f85ea5609d7ab07a60dc20a7ba1ea4de4ca8b424e347aa52e636bf0424ac` (`benchmarks/manifests/mosaic2_trace_v1.json`) |
| Model file + SHA-256 | `smollm2-135m-q8_0.gguf` (local: `~/open-discovery/torchless/models/smollm2-135m-q8_0.gguf`, 144811360 bytes) |
| Freeze timestamp | `2026-12-17T14:42:00+05:30` (pre-confirmatory; pilots only before this) |

---

## 1. Question and hypotheses

**Question.** Under an identical, predefined dynamic workload trace (multi-session arrivals, heterogeneous prompt lengths, stepwise memory-pressure changes), does a *predictive* MOSAIC controller improve latency protection for interactive requests over the current *reactive* EMA controller, without breaking token exactness or imposing preregistered unacceptable costs elsewhere?

This is the falsifiable comparison identified as “NOT YET TESTED” in `research/MOSAIC2_GAP_AUDIT.md` (predictive management: MISSING; SLO-aware scheduling: MISSING; current controller explicitly reactive EMA).

**Primary hypothesis (directional, preregistered threshold):**

- H1: Median paired p95 latency ratio (Predictive / Reactive) for interactive-class requests ≤ **0.90×**, with the upper 95% paired-bootstrap CI < 1.00×.
- H0 / fail: ratio > 0.90×, or CI includes/exceeds 1.00×, or any binding guardrail in §6 fails.

The 0.90× value is a **decision threshold**, chosen a priori in the same spirit as the v1 C1 criterion (≤0.90× with CI below 1.0). It is not a predicted effect size.

**Claim wording if H1 passes:** “The MOSAIC 2.0 predictive controller (forecast-based placement + anticipatory demotion + SLO class weights, as a bundle) beat the reactive EMA controller on the preregistered trace/hardware.” No claim that forecasting alone caused the effect unless the exploratory ablations (§8.4) independently support it.

**Claim wording if H1 fails:** “Predictive control did not demonstrably improve on reactive control under this trace/hardware.” Secondary wins do not override a primary fail.

---

## 2. Arms

Both arms run the same server process architecture (Option B: custom HTTP front-end over patched libllama, `python/mosaic_server.py`-family), the same models, tiers, and driver. Only the placement controller differs.

### 2.1 Reactive arm (control — current EMA controller)

Defined operationally as the current `AdaptiveController` behaviour (`include/mosaic/cost_model.hpp`):

- EMA cost rates, α = 0.2, for SSD read/write, compress/decompress, recompute; per-call overhead terms as currently calibrated.
- On each budget-enforcement point, demote blocks greedily by smallest predicted restore-cost increase per byte freed, subject to existing hysteresis dead-band and minimum residency (**4 ticks**).
- Lossy tiers disabled (`allow_lossy = false`): eligible tiers are RAM, lossless Zlib-RAM, SSD-Raw only. Recompute tier disabled in both arms for this experiment (v1 evidence: recompute never wins at ≤2048 tokens; disabling removes a high-variance path).
- Acts only on the **current** accounted budget. No forecast, no pre-demotion before a budget tightening, no request-class weights (class-blind).
- Starts each episode from identical EMA priors; calibration state reset per episode after server restart (§7).

### 2.2 Predictive arm (treatment)

Same EMA cost model, priors, hysteresis, minimum residency, tiers/codecs, and hard budget as Reactive — plus a causal predictor operating only on information available up to the current decision point:

1. **Reuse forecast:** per-session/per-block probability of reuse within horizon **H = 8 completed requests** (preregistered), estimated from session inter-arrival gaps over the last ≤4 turns and block last-access ticks. Unseen sessions use the overall observed base rate (persistence prior).
2. **Demand/pressure forecast:** next budget step forecast from observed `budget_frac` history and completed-request counts since the last step (phase-length history). On macOS the pressure signal is the squeezer-coupled accounted budget (§4.3), **not** Linux PSI (see §10, claim boundary). The predictor must not read the future trace file, future pressure schedule, or future prompt lengths.
3. **Placement score (reference formula, to be frozen verbatim in config before pilot):**
   `score_per_byte(b) = R̂(b, tier) · (1 − p_reuse(b, H)) · w_class(session(b)) / bytes_freed(b)`, demoting lowest-score blocks first; `w_I = 1.0`, `w_B = 0.75` (pre-freeze tuning candidate; pilots evaluated 0.5/0.75/0.9 — see §13 amendments; 0.75 least-bad). Where `R̂` is the same EMA predicted restore cost Reactive uses — the treatment adds reuse probability, class weight, and forecast timing, not a different cost model.
4. **Anticipatory demotion:** at decision points (session arrival, prefill→generation switch after GEN1 = 8 tokens as in the current server, turn completion, pressure-barrier), Predictive may demote predicted-cold blocks *before* the forecast budget tightening takes effect. Reactive is invoked at the same decision points but only in response to the current budget.

**Shared invariants (both arms, audited in pilot):** hard accounted-RAM budget never knowingly exceeded by the controller logic; identical thread/pool/context configuration; identical prompts, generation lengths, order, and pressure barriers; identical server restart/reset discipline; forecast/decision inputs logged (§9) so oracle leakage can be audited post hoc.

**Prohibited for Predictive:** access to future trace events; different codecs/tiers; extra threads; larger budget; skipping the snapshot/demote/restore path; demoting blocks of a session that has not yet been admitted in the trace.

### 2.3 Prerequisites — experiment is void until these pass

The live-pressure demo (paper §6.6 / Appendix B) proved the mechanism at pool = 2 with a **per-request** BlockManager and request-scoped contexts. MOSAIC 2.0 predictive placement across sessions requires semantics that do not yet exist (Gap Audit milestone 1). Confirmatory runs must not start until a pilot (Phase 0, §8.1) demonstrates, with artifacts committed:

1. **8 pinned sessions** (pool = 8, threads = 1/session, as in `benchmarks/test_scheduler8.py`), each token-exact vs its own sequential unmanaged baseline under genuine concurrency, outputs pairwise distinct, clean shutdown exit 0.
2. **Shared accounted budget** across active sessions (in place of independent per-request budgets), with the nominal-budget formula frozen in config and identical for both arms.
3. **Per-request `budget_frac`** passed explicitly by the driver (no reliance on a global mutable server field read mid-flight, which races under concurrency).
4. **Causal predictor logging:** every forecast logs its input features and timestamp/request-index, enabling the oracle-leakage audit and the manipulation check (§8.1).

If (1)–(4) cannot be implemented as specified, this protocol stops and must be re-drafted/re-preregistered — results obtained under per-request budgets must not be reported as a predictive cross-session result.

---

## 3. System under test (frozen configuration)

| Item | Frozen value |
|---|---|
| Hardware | 2017 Intel i7 MacBook (6C/12T, 16 GB, AVX2, macOS), AC power, CPU-only, no GPU |
| Primary model | SmolLM2-135M Q8_0 (all primary criteria) |
| Secondary model | SmolLM2-1.7B Q8_0 (descriptive scale check only, §8.3) |
| Backend | Option B server over patched libllama (F32 KV copy-out/in/reclaim), `n_ctx = 2048`, tokens-per-block = 8 |
| Pool / threads | 8 pinned sessions, 1 decode thread per session (deliberate scaling choice vs. the pool=2/threads=2 demo; recorded as a deviation/threat in §11) |
| Tiers/codecs | RAM, Zlib (lossless), SSD-Raw with CRC32 + fsync on internal native filesystem. FP16/INT8 lossy codecs OFF in both arms; recompute OFF |
| SSD location | Internal drive, native filesystem, tier directory wiped before every episode (v1 lesson: virtiofs inflated SSD-bound times ~2×) |
| EMA | α = 0.2, priors and overheads as in current `cost_model.hpp`, identical both arms |
| Min residency / hysteresis | 4 ticks / current dead-band, identical both arms |
| Decoding | Greedy argmax (server `_greedy` behaviour), fixed `max_tokens` per request, no sampling |

---

## 4. Workload trace (MOSAIC2-TRACE-v1)

One frozen trace template, identical for every paired block and both arms. Repetitions are therefore system repetitions on a single workload instance (v1 precedent; external-validity threat noted in §11).

### 4.1 Sessions and arrivals

- **8 logical sessions:** I1–I4 (interactive class) and B1–B4 (batch class), pinned to 8 pool backends for the episode.
- **Closed-loop arrivals:** all 8 sessions submit turn 1 at episode start. A session submits its next turn only after its previous turn completes, plus a minimum think time (Interactive: 0 s; Batch: 2 s). A work-conserving driver submits requests in frozen trace order (round-robin I1,B1,I2,B2,I3,B3,I4,B4 per turn) whenever the target session is idle and its think time has elapsed. Actual submission/completion wall-clock times are recorded per request; the *event list* (order, session, prompt, lengths, pressure phase) is identical across arms even though wall-clock spacing will differ endogenously.
- No cancellations, no mid-episode session joins/leaves in this protocol (cancellations belong to Gap Audit milestone 5 and are out of scope here; §12).

### 4.2 Requests (prompts and generation)

Each request is self-contained (full prompt every turn), which makes its unmanaged reference well-defined regardless of session history:

| Class | Prompt tokens (exact, after tokenization) | `max_tokens` | Pattern |
|---|---|---|---|
| Interactive | 192 (odd turns) / 448 (even turns) | 16 | Alternates by turn parity |
| Batch | 896 | 32 | Every turn |

- Prompts are built deterministically from `benchmarks/data/pride_and_prejudice.txt` (Project Gutenberg; source-file hash recorded in the trace manifest). Session prefix `[Session <id> <class>]` is prepended and counted in the token target. Interactive sessions advance their source offset by 512 characters/turn (overlapping, session-specific text — high expected reuse); Batch sessions advance by 4096 characters/turn (non-overlapping — low reuse). Trace generator extends text until the exact token count is reached, then asserts the count; the driver re-tokenizes and asserts equality with the manifest before submission. Prompt-length bucket assertion failure = invalid episode (§7.4).
- Max context check: 896 + 32 ≪ 2048 default-context cap minus margin. Long-context (≥8K) behaviour is out of scope (single-session proof only, per Gap Audit scope freeze).

### 4.3 Pressure steps (squeezer-coupled accounted budget)

Replicates the Appendix B mechanism: a separate squeezer process (`benchmarks/pressure_squeezer.py`, cap 6144 MB of the 16 GB machine) allocates real external RAM; the driver couples level → accounted budget via the mapping used in the recorded demo (0% → 100%, 35% → 72%, 70% → 44%; i.e. `budget_frac = 1 − level·0.8`).

| Level | Squeezer target | Budget frac |
|---|---|---|
| 0% | 0 MB | 1.00 |
| 35% | 2150 MB | 0.72 |
| 70% | 4301 MB | 0.44 |

Pressure changes occur only at **phase barriers**: submissions pause, the squeezer target is set, the driver waits until allocated ≥ 90% of target (40 s timeout, as in `demo_live_pressure.py`) plus a 1 s settle, then resumes. Barrier start/end times are logged and count toward episode makespan for both arms.

| Phase | Requests (trace order) | Pressure | Budget | Scored? |
|---|---|---|---|---|
| W (warmup) | 1–16 | 0% | 1.00 | No — calibration/learning only; exactness still gated |
| A | 17–32 | 0% | 1.00 | Yes |
| B | 33–48 | 35% | 0.72 | Yes |
| C | 49–64 | 70% | 0.44 | Yes |
| D | 65–80 | 35% | 0.72 | Yes |
| E | 81–96 | 70% | 0.44 | Yes (second shock) |
| F | 97–112 | 0% | 1.00 | Yes (release) |

16 requests/phase = 2 turns × 8 sessions, so every phase contains exactly 8 Interactive and 8 Batch requests. Per episode: **112 requests** (14 turns/session; 96 scored: 48 Interactive, 48 Batch). During W, Reactive calibrates its EMA rates and Predictive learns session/pressure periodicities under identical exposure; W is excluded from all latency/SLO metrics but included in the exactness gate.

Prior context (not a 2.0 result): the recorded Appendix B demo showed 0 / 728 / 1542 demoted blocks and 4.21 / 5.72 / 6.72 s latency at 0 / 35 / 70% for a single pool=2 request per level, token-exact throughout. This protocol tests whether *predictive* placement improves on Reactive when those steps arrive inside a concurrent multi-session trace with warmup history to learn from.

### 4.4 Unmanaged reference (exactness ground truth)

Before confirmatory blocks, each of the 112 trace requests is run once **unmanaged** (single backend, threads = 1, backend reset between requests) and its token list stored by request ID. Every managed-arm request in every episode must match its reference exactly. Referencing is arm-independent and precomputed, so references cannot be influenced by either treatment. One-time cost is estimated in §8.2.

---

## 5. Metrics

### 5.1 Primary metric

**p95 end-to-end latency of Interactive-class scored requests, per episode**, where latency = driver submit time (immediately before HTTP POST) → response-complete time, queue/checkout wait included. Per episode, p95 uses the preregistered percentile definition (linear interpolation, NumPy default) over that episode's 48 Interactive scored requests. The unit of analysis is the **paired block (episode pair)**, not the individual request (requests within an episode are correlated; pooling them as independent would inflate n — a flaw the v1 audit explicitly flagged in prior work).

Rationale for choosing p95-Interactive over SLO-violation rate as primary: it is continuous (more statistical power at small block counts), directly measures the latency protection MOSAIC 2.0 claims, needs no absolute threshold to be non-degenerate, and mirrors the v1 paired-bootstrap methodology. SLO violations are retained as a binding guardrail + secondary (§5.3, §6).

### 5.2 Exactness gate (binding, reported per request)

- Token-exact: managed tokens == unmanaged reference tokens for the same request ID.
- Applies to **every** request in **every** phase (including warmup) and both arms. Reported as exact-request count / total, and mismatch token counts.

### 5.3 Secondary metrics (per episode, then summarized across blocks)

| Metric | Definition |
|---|---|
| SLO violation rate, Interactive | Fraction of scored I requests with latency > **15.0 s** (**preregistered threshold**, 135M trace only; rationale: ≈3–4× the prior demo's single-session unmanaged latency allowing for 8-way contention; fixed a priori, not tuned on either arm) |
| SLO violation rate, Batch | Fraction > **45.0 s** (**preregistered threshold**), descriptive |
| p95 / median latency, Batch; p95 / median, all requests | Same percentile method as primary |
| Episode makespan | First submit → last completion (includes barriers, restarts excluded) |
| Demotions / restores | Block moves RAM→{Zlib,SSD} and reverse, per episode and per request; tier counts after demote |
| SSD bytes written / read | BlockManager counters per episode (reset per episode) |
| Budget compliance | At each logged enforcement: accounted bytes vs budget; fraction of decision points over budget, and overage bytes (min-residency-protected blocks itemized) |
| Controller overhead | Forecast + scoring + enforcement ms per decision point (median and p95 per episode) |
| Throughput / resources | Scored tokens/s over makespan; server peak RSS; squeezer allocated/RSS |
| Fairness | Per-session median latency; worst/best ratio within class |
| Predictor diagnostics (exploratory) | Forecast error for next-step timing (in completed requests); reuse-in-H classification accuracy vs persistence baseline; “wasted demotion” rate = fraction of demoted blocks restored within H requests; decision-divergence rate vs Reactive (manipulation check) |

Predictor diagnostics are exploratory and cannot rescue a primary fail.

---

## 6. Success criterion (fixed in advance, conjunctive)

The experiment is declared **PASS** only if **all** of the following hold on the confirmatory 135M data:

| # | Criterion | Preregistered threshold |
|---|---|---|
| G1 | Exactness gate | **100%** of requests token-exact in both arms, all episodes. Any mismatch ⇒ FAIL (episode retained and reported; never re-run to pass) |
| P1 | **Primary efficacy** | Paired median-of-block-ratios p95-I (Predictive/Reactive) **≤ 0.90×** AND upper 95% paired-bootstrap CI **< 1.00×** |
| G2 | SLO guardrail | Median paired difference in Interactive SLO-violation rate (Predictive − Reactive) **≤ +5 percentage points** (non-inferiority margin, preregistered) |
| G3 | No-harm: makespan | Median paired makespan ratio Predictive/Reactive **≤ 1.05×** (blocks latency-hiding via off-path pre-work) |
| G4 | No-harm: Batch p95 | Median paired Batch p95 ratio **≤ 1.10×** (bounded sacrifice for Interactive protection) |
| G5 | No-harm: SSD traffic | Median paired SSD bytes written ratio **≤ 1.25×** and read ratio **≤ 1.25×** |

Otherwise the verdict is **FAIL** for the primary claim, with each component reported individually. No threshold may be relaxed, no subgroup (e.g. a single pressure phase or prompt bucket) promoted to primary after seeing data, and no additional blocks may be added after inspecting the ratio (no optional stopping). Phase- and bucket-level breakdowns are exploratory only.

---

## 7. Procedure

### 7.1 Per paired block

1. Randomised arm order for the block (pre-generated list, §7.3). Minimum 3 min idle/cool-down between episodes (thermal discipline, identical both arms).
2. Fresh server process + fresh squeezer per episode; wipe SSD tier directory; reset EMA state to priors; set pressure 0; verify ≥90% squeezer target at each barrier.
3. Replay the frozen trace via the driver (planned artifact: `benchmarks/mosaic2_predictive_vs_reactive.py`, driven by the frozen trace manifest + config). Log per-request records (§9) and per-decision predictor/Reactive logs.
4. Graceful shutdown must exit 0; squeezer terminated and verified released. Non-zero shutdown is recorded (SOAK/leak evidence) but does not by itself invalidate latencies unless accompanied by a §7.4 failure.

### 7.2 Environment checklist (recorded per block)

AC connected; no other user applications; free disk > 20 GB on internal drive; swap activity noted at episode start/end (`vm_stat`); OS version, commit/config/trace hashes, model path + SHA-256, start/end timestamps, ambient note. Any checklist item unmet ⇒ episode flagged before it starts, not after results are seen.

### 7.3 Randomisation

Arm order per block is drawn from seed **20261217** (frozen in config; sequence for up to 9 blocks generated at freeze, first *n* used after pilot sizing, §8.2). Analysis code is written and tested on pilot/synthetic data before confirmatory runs and then frozen; it consumes arm labels mechanically with no manual episode selection.

### 7.4 Invalid-episode rules (exhaustive, applied contemporaneously)

An episode pair may be marked invalid **only** for infrastructure causes logged at the time: server crash / checkout timeout; squeezer fails 90% target within 40 s; OS OOM/swap-thrash event; prompt-length assertion failure; disk-full. Invalid pairs are preserved, reported with reason codes, and replaced once with the same arm order. **Exactness mismatches are never invalidating** — they count toward G1 failure. Latency outliers are never invalidating.

---

## 8. Repetitions, pilot, and feasibility

### 8.1 Phase 0 — pilot (all data excluded from confirmatory analysis)

1. **Scheduler gate:** run `benchmarks/test_scheduler8.py`; must pass §2.3(1). (As of the Gap Audit, pool=2 is proven; pool=8 has a test script but no passing artifact on record.)
2. **Timing pilot:** one full-trace episode per arm (Reactive first, then Predictive) with full logging. Used only to (a) verify no crashes/OOM/swap, exactness holds at 8 sessions, barriers converge; (b) measure episode duration for block-count sizing (§8.2); (c) run the **manipulation check**: Predictive's chosen demotion sets / pre-demotion timing must differ from Reactive's at ≥10% of scored decision points (preregistered operability threshold). If arms behave identically, stop and fix the predictor — do not proceed to a vacuous comparison.
3. Pilot latencies, ratios, and SLO rates are **not** reported as evidence and must not be used to adjust §6 thresholds.

### 8.2 Confirmatory block count (135M primary)

Target **n = 9 paired blocks** (18 episodes). Outcome-blind sizing rule from pilot timing only: let `t_max` = max pilot episode duration (either arm). Choose the largest of {9, 7, 5} such that projected active confirmatory time (`2 · n · t_max` + restart/barrier allowance) ≤ 150 min. If even n = 5 projects > 180 min, stop and report the experiment infeasible on this hardware rather than shortening the trace post hoc.

Feasibility estimate (to be confirmed by pilot, not a result): prior demo requests of comparable prompt size completed in ~4–7 s at pool = 2; at pool = 8 / threads = 1 an episode (112 requests, 8-way closed loop) is plausibly a few minutes. On that basis 18 episodes ≈ 1–1.5 h active time plus cool-downs — feasible on this laptop over one or two sessions. One-time unmanaged reference generation (112 sequential requests) is estimated at 10–20 min. Total primary effort therefore fits within roughly a half-day of machine time, with episodes split across days and restarts between blocks to bound thermal drift.

### 8.3 Secondary scale check (SmolLM2-1.7B)

Reduced trace: 4 sessions (2I + 2B pinned), Interactive 192/384 tokens / 16 gen, Batch 640 tokens / 24 gen, 8 warmup + 48 scored requests (6 pressure segments × 8). **n = 5 paired blocks** if pilot episode ≤ 10 min, else n = 3, else not run and reported as not executed. Descriptive only: no SLO thresholds, no pass/fail — the v1 scale check already showed the adaptive advantage diluting at 1.7B (0.931× vs static SSD), so a 1.7B result here bounds, not establishes, scaling.

### 8.4 Exploratory ablations (attribution, not powered for claims)

If time remains after the primary, n = 3 paired blocks on the 135M trace for: (a) Reactive + SLO class weights only (no forecast/pre-demotion); (b) Predictive with class weights = 1 (forecast only). These isolate the bundle components of §2.2. They cannot overturn a primary verdict in either direction.

### 8.5 Linux PSI variant (conditional, separate from primary)

`/proc/pressure/memory` does not exist on macOS. A PSI-fed predictive variant may be run only on Linux (VM/container on this machine or another x86_64 host would violate the single-machine constraint and must be labelled as such), with a shortened trace, native-filesystem SSD, and the same primary metric definition reported descriptively. PSI results are required for Gap Audit finish-line item 3, but are **not** part of this protocol's pass/fail and must not be pooled with macOS episodes.

---

## 9. Statistical analysis (frozen before confirmatory runs)

Unit of analysis: paired block. For block *b*, `r_b = p95_I,Predictive,b / p95_I,Reactive,b`.

- **Point estimate:** median of `r_b` across blocks (median-of-ratios; cf. v1's paired median-of-medians reporting).
- **Interval:** 95% paired bootstrap CI, resampling blocks with replacement, B = 10,000, seed 20261217; report 2.5/97.5 percentiles. Also report every per-block ratio (forest-style table) — with small n the bootstrap is coarse and per-block values are the honest evidence.
- Secondary ratios (Batch p95, makespan, SSD bytes) and SLO-rate differences use the same paired-median + bootstrap reporting; guardrail decisions use point estimates per §6.
- No per-request pooling for inferential claims; pooled SLO counts are descriptive only.
- All confirmatory episodes (including invalid-pair replacements and any exactness failures) appear in the report. Analysis script and raw artifacts are committed add-only, mirroring the v1 freeze discipline (`mosaic-v1.0` tag never moved; this experiment gets its own results namespace).

**Per-request log schema (minimum):** `block_id, arm, request_id, session_id, class, phase, trace_index, prompt_tokens, prompt_sha256, max_tokens, pressure_level, budget_frac, squeezer_alloc_mb, submit_ts, complete_ts, latency_s, tokens, token_exact, demoted, restores, tier_counts, ssd_bytes_written, ssd_bytes_read, phases_s, server_rss_mb, invalid_reason`.  
**Per-decision log schema (minimum):** `episode_id, decision_index, decision_point_type, budget_frac_at_decision, accounted_bytes, forecast_inputs_hash, p_reuse_summary, chosen_tier_counts, demoted_count, decision_ms` (Predictive); Reactive logs the same minus forecast fields.

---

## 10. Scope and claim boundaries

This experiment, if it passes, supports exactly Gap Audit finish-line item 2 (predictive > reactive on the preregistered trace) and partially item 4 (SLO-weighted protection of Interactive latency, within the §2.2 bundle), while re-asserting item 5 (token exactness every run) and contributing to item 7 (script + raw artifacts vs the reactive baseline). It does **not** establish: 32-session scale (item 1; this trace peaks at 8), Linux PSI autonomy (item 3), soak/leak freedom (item 6), or full independent reproducibility (item 8). Remote/heterogeneous memory, lossy codecs, recompute-tier revival, dashboard/UI evidence, and 7B/32K-context claims remain out of scope, per the Gap Audit scope freeze.

---

## 11. Threats to validity

**Internal.**
- *Thermal / order effects:* a laptop under sustained 8-session load throttles; mitigated by randomised AB/BA order, ≥3 min cool-downs, fresh processes, environment logging. Residual drift remains possible and is why blocks are paired back-to-back.
- *Bundle confound:* treatment = forecast + pre-demotion timing + class weights + (shared-budget semantics both arms share). Ablations (§8.4) are exploratory; primary claim is about the bundle.
- *Oracle leakage:* mitigated by causal-input logging, input-hash audit, and the pilot manipulation check; a predictor secretly reading the trace would also be caught by decision-divergence diagnostics only partially — code review at freeze is required.
- *Off-path work hiding:* pre-demotion during barriers could shift cost off the request critical path; mitigated by G3 (makespan) and G5 (SSD bytes) guardrails.
- *Squeezer coupling is synthetic:* pressure acts through accounted-budget coupling exactly as in Appendix B; OS-true pressure response (PSI) is a separate variant (§8.5). Both arms face identical coupling.
- *Concurrency numerics:* 8-way execution must be proven token-exact in pilot (§2.3); the gate G1 treats any contamination as failure, not noise.
- *Thread-count deviation:* threads = 1/session at pool = 8 differs from the demo's pool = 2 / threads = 2; results must not be directly latency-compared to Appendix B numbers.

**Construct.**
- SLO thresholds (15 s / 45 s) are hardware- and trace-specific conventions fixed a priori; absolute violation rates will not transfer to other machines, but paired comparisons under identical thresholds are meaningful. The primary metric avoids this dependency.
- Step pressure functions and closed-loop think times are synthetic; real clients are open-loop with cancellations (out of scope).
- Greedy fixed-length generation has no EOS/cancellation behaviour.

**External.**
- Single 2017 Intel MacBook (AVX2, macOS), single OS, single model family, F32-KV llama.cpp patch (slower than production F16 KV — noted in v1), prompts ≤ 896 tokens, 8 sessions, one prompt source (Pride and Prejudice), one frozen workload instance. No generalisation to 32 sessions, 32K context, 7B models, ARM64, Linux, or GPU serving is claimed.

**Statistical.**
- Small block counts (5–9) yield wide, coarse bootstrap CIs; the PASS rule demands CI < 1.0, so the experiment is powered only for large, consistent effects. p95 within an episode rests on the top ~2–3 of 48 Interactive requests and is intrinsically noisy; per-block ratios are reported so readers can judge consistency. Multiple secondaries are unadjusted and exploratory beyond the §6 guardrails.

---

## 12. Out of scope

Lossy compression (INT8/FP16 — closed negative result in v1, C7 FAIL), recompute tier, compression-codec selectivity, remote/NVMe/RDMA memory, dashboard development, upstream `llama-server` binary path (Option A; this protocol uses Option B), streaming/TTFT instrumentation, cancellations and joins/leaves, 16/32-session scaling, and any threshold changes after confirmatory data collection begins.

---

## 13. Deviations and amendments log

| Date | Amendment / deviation | Made before confirmatory data? | Rationale |
| 2026-12-17 | Trace §4.2 interactive prompts use a fixed session start with alternating 192/448-token lengths (turn t+1 extends/shortens the same prefix); Batch start advances 4096 chars/turn as written. | Yes (pilot phase) | A moving interactive start (literal 512-char advance) would share only the ~5-token session prefix, contradicting the stated high-reuse intent; fixed-start alternation realizes the intended overlap. Recorded in trace manifest metadata. |
| 2026-12-17 | Shared-budget semantics for pilot (§2.3 prerequisite 2): aggregate cap 384 MB fixed-share partitioned across 8 sessions (48 MB/session) via `--total-ram-budget-mb`, PLUS explicit per-request `budget_frac` from the driver (§4.3 phase values). Freeze must confirm or replace this formula before confirmatory blocks. | Yes (pilot phase) | Server has no runtime aggregate-cap endpoint; static aggregate + explicit frac is the closable subset in the current server. Pilot episodes ran under this formula in both arms identically. |
| 2026-12-17 | Phase-0 pilot executed (§8.1): one full-trace episode per arm (Reactive first). Both 112/112 token-exact, no errors, all barriers squeezer-ok, shutdown 0 both arms. Manipulation check: Predictive decision divergence 78.6% (≥10% threshold PASS). Timing: t_max = 317 s → §8.2 sizing selects n = 9 blocks (2·9·317s ≈ 95 min ≤ 150 min). Pilot latencies are descriptive only and were not used to adjust §6 thresholds. Operability flag (not a threshold change): as configured, Predictive demoted ~2.1× Reactive blocks with makespan +20% and SSD written ~2.1× in pilot — arm aggressiveness must be re-examined and frozen before confirmatory blocks; if unchanged, G3/G5 guardrail risk is high. | Yes (pilot phase) | §8.1 gates (scheduler ✓ §2.3(1), timing, manipulation) must pass before freeze/confirmatory. First Reactive attempt (96/112) was a driver startup race (workers submitted before server health; all 16 failures connection-refused in warmup, all 96 scored exact) — superseded by health-gated rerun (112/112); both artifacts retained. |
| 2026-12-17 | Predictive arm class weight `w_B` changed 0.5 → 0.75 (interactive `w_I` unchanged at 1.0). §2.3/§13 updated; code comment updated. | Yes (pre-freeze tuning; no confirmatory data exist) | Pilot showed over-aggression: Predictive made 2.1× Reactive demotions/SSD and +20.4% makespan (+24% batch p95) at w_B=0.5, creating G3/G5 guardrail risk under identical §6 thresholds (thresholds unchanged). Raising w_B eases batch demotion pressure (less total demotion) while preserving class differentiation. This is a pre-freeze arm-parameter choice, not a threshold relaxation; a follow-up pilot under the frozen config is required before confirmatory blocks. |
| 2026-12-17 | Follow-up Phase-0 predictive pilot rerun under w_B=0.75 (same trace/refs/driver; reactive baseline unchanged, predictor off in reactive). Predictive 112/112 exact, shutdown 0, divergence 78.6%. Descriptive ratios vs reactive baseline (263.6s / 6.87s p95I / 18.99s batch p95 / 59896 demotions / 739MB SSD): p95I 6.94s (1.009×), batch p95 21.07s (1.109×), makespan 295.1s (1.119×), demotions 88712 (1.481×), SSD written/read 1095MB (1.481×). | Yes (pilot phase, descriptive only; no §6 threshold changed) | w_B=0.75 improved all guardrail-risk signals vs w_B=0.5 pilot (was 1.049×/1.239×/1.204×/2.099×/2.099×) but single-pilot ratios still exceed G3/G4/G5 margins and P1 shows no interactive-p95 win. Confirms over-aggression reduced, not eliminated. Do not freeze/confirmatory-run as a "passing" config; next pre-freeze options are (a) another small tuning (e.g. w_B 0.9 or softer glide) + pilot, (b) freeze as-is and accept likely FAIL as a valid preregistered outcome, or (c) re-scope predictor. Any choice must be frozen before confirmatory. Artifact: `benchmarks/results/mosaic2_pilot_predictive_20261217_132645.json`. |
| 2026-12-17 | Predictive arm class weight `w_B` changed 0.75 → 0.9 (interactive `w_I` unchanged). | Yes (pre-freeze tuning; no confirmatory data exist) | w_B=0.75 pilot still showed guardrail-risk (makespan 1.119×, SSD 1.481×, batch p95 1.109×) and no P1 win; easing batch weight further to reduce unnecessary batch demotion while retaining class differentiation. §6 thresholds unchanged. Requires follow-up pilot before freeze. |
| 2026-12-17 | Follow-up Phase-0 predictive pilot rerun under w_B=0.9. Predictive 112/112 exact, shutdown 0, divergence 64.3%. Descriptive ratios vs reactive baseline: p95I 8.47s (1.232×), batch p95 23.57s (1.241×), makespan 315.6s (1.197×), demotions 66488 (1.110×), SSD 821MB (1.110×). | Yes (pilot phase, descriptive only) | w_B=0.9 reduced demotion/SSD volume (within G5) but made latency materially worse than reactive and worse than w_B=0.75; class weight alone is not the fix. Reverted candidate to w_B=0.75 (least-bad of 0.5/0.75/0.9). No §6 threshold changed. Artifact: `benchmarks/results/mosaic2_pilot_predictive_20261217_134245.json`. |
| 2026-12-17 | Reverted pre-freeze candidate to `w_B=0.75` after 0.9 pilot regression. | Yes (pre-freeze tuning) | 0.75 remains least-bad on observed pilot metrics; still no P1 win and G3/G4/G5 risk remains on single pilot. Confirmatory freeze requires an explicit choice: freeze w_B=0.75 knowing likely FAIL risk, or re-scope predictor mechanism (glide/anticipation) before freeze. |
| 2026-12-17 | Predictor glide softened to 0.5× (`adj = base_frac + (fc-base_frac)*prog*0.5`) with w_B=0.75 retained. | Yes (pre-freeze mechanism tuning; no confirmatory data) | Class-weight sweep (0.5/0.75/0.9) showed weight alone does not yield P1 win and trades demotion volume for latency; anticipatory glide is the remaining aggressiveness lever. One minimal mechanism change before freeze; pilot required; §6 thresholds unchanged. |
| 2026-12-17 | Follow-up pilot under w_B=0.75 + glide 0.5×. Predictive 112/112 exact, shutdown 0, divergence 78.6%. Descriptive ratios vs reactive baseline: p95I 6.94s (1.010×), batch p95 21.06s (1.109×), makespan 305.7s (1.160×), demotions 88712 (1.481×), SSD 1095MB (1.481×). | Yes (pilot phase, descriptive only) | No P1 win; demotions/SSD identical to w_B=0.75 full-glide, makespan slightly worse. Glide soften not helpful; reverted to full glide with w_B=0.75 as frozen candidate. Artifact: `benchmarks/results/mosaic2_pilot_predictive_20261217_144213.json`. |
| 2026-12-17 | **Protocol freeze for confirmatory runs** (w_B=0.75, full glide, reuse boost +0.15@p>=0.3, H=8, thresholds §6 unchanged). | Yes (freeze before confirmatory) | 4 pre-freeze pilot configs evaluated; none showed P1 win on this single trace. Proceeding with confirmatory per preregistered §6 to produce an honest PASS/FAIL (negative outcome is publishable). No threshold/arm-definition changes after this row. |

Any change to arms, trace, thresholds (§5–§6), block-count rule, or analysis after freeze requires a dated entry here **and** must precede the first confirmatory episode to remain valid; changes after that point reclassify affected analyses as exploratory.

---

### Appendix — Result table shells (empty at freeze; fill mechanically from frozen analysis script)

**Table 1 (shell): Primary.** Columns: block, arm order, Reactive p95-I (s), Predictive p95-I (s), ratio. Summary row: median ratio, 95% CI, G1 exactness counts, verdict vs P1.

**Table 2 (shell): Guardrails/secondaries per episode.** Columns: block, arm, SLO-I %, SLO-B %, Batch p95 (s), makespan (s), demoted, SSD written/read (MB), overhead p95 (ms). Summary rows: paired median ratios/differences vs G2–G5 thresholds.

**Table 3 (shell): Exploratory.** Predictor diagnostics, per-phase and per-bucket latency breakdowns, 1.7B descriptive ratios, ablation outcomes — each labelled exploratory.
