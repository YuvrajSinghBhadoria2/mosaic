# MOSAIC — Final Project State (Phase Zero, 2026-12-12)

Autonomous completion mission baseline. Sources: FINAL_RESEARCH_AUDIT.md,
BENCHMARK_RESULTS.md (post-remediation), EXPERIMENT_DESIGN.md (preregistration),
../docs/EXPERIMENT_REMEDIATION_PLAN.md, live process/artifact inspection this session.
Workspace is not a git repository (no commits possible; local file state is truth).

## 1. Engineering status — COMPLETE with one open validation item
- C++17 core (`include/mosaic/`, `src/`): block manager + RAM/compressed/SSD/
  dropped tiers, codecs (Raw/Zlib/FP16/INT8), cost model, adaptive controller
  (v2 single-pass), pressure monitor, HwInfo, C ABI. 68/68 unit tests verified
  three ways (Release, fresh build, ASan+UBSan — all by independent audit).
- Decision-compute instrumentation added during remediation (C4 measurable).
- **Open:** ThreadSanitizer never run (queued Phase 1 task). Concurrency stress
  = 4-thread hammer in unit tests only (no long stress run).
- Backend: vendored Torchless + KV-accessor patch (verified; upstream untouched).

## 2. Experiment status
| Exp | Status | Evidence |
|---|---|---|
| A stable | DONE | exp_A_20261212_191845 (budgets 100/50/25%, gen128, block64) |
| B pressure step | DONE | exp_B_20261212_183432 (100→25% @gen64; replan=0 adaptive) |
| C lengths | DONE (deviation) | exp_C_128/512/2048 (2048 reps=3; 4096 infeasible: ctx cap) |
| D block sizes | PARTIAL | block sweep in ablations (gen16 workload-shift context, not §2-D protocol) |
| E SSD patterns | DONE | exp_e_20261212_180830 (36 cells) |
| F compression/PPL | DONE | exp_f_ppl_175541 (C7 FAIL: ΔPPL +0.171% pass, argmax 94.5% fail) |
| G crossover | DONE L≤1024; G2 crash | crossover_171211 complete; exp_g2 crashed at CSV save (script fixed, rerun pending) |
| H workload shift | DONE reduced (v1/v2) + EXPANSION RUNNING | H2 low trace running (pid 36484), shift queued |
| I concurrency | CRASHED | exp_i_run.log: restore failure seq0/blk0; no artifacts. Fix+rerun pending |
| J held-out MAPE | DONE (C8 FAIL) | exp_j_180745: frozen params hashed; MAPE ssd18.5/int8 26.6/fp16 3.3/zlib 3.2/recompute 12.5; agreement 1.00; predicted crossover none = measured none |

## 3. Statistical status
- C1 bootstrap DONE (bootstrap_c1.json): paired-block 95% CI [0.646,0.952] upper<1
  -> formal legs PASS (n=5 discreteness caveat; Wilcoxon p=0.0625 floor).
- C7 DONE -> FAIL (transparency refuted). C8 DONE -> FAIL (bias/MAPE subcriteria).
- C2: Exp A ample cells now exist (needs analysis vs 1.05x rule — pending doc).
- C3: Exp A tight cells exist (pending analysis vs 1.10x rule).
- C4: decision-compute instrumented; A/B runs carry decision_compute_s (analysis pending).
- C5: A/B/C series sidecars carry per-step accounted samples (analysis pending).
- C6: argmax leg PASS everywhere; logit leg measured in A/B/C (logit_maxdiff in CSVs).
- C9 oracle: NOT TESTED (not constructed). C10: depends on Exp I rerun.

## 4. Visualization status
Wave 1 + reference-style redesign + blog-style (greige/clay) restyle complete:
fig00 cover, fig01 (+dark), fig02–07, arch_* (4). Minimalist paper-style
data-figure pass: fig02/03 regenerated; fig04–07 rerun pending this session.
Gaps: Exp A/B/C/H2/I/G2 figures (Wave 2, after queue + G2/I reruns).

## 5. Paper status
PAPER_DRAFT.md = structured draft with measured numbers for H/G/F/J/B/E,
§2/§8 written, but NOT a complete paper (no full Problem Formulation,
Experimental Setup, Statistical Evaluation, References sections as final text).
Phase 5 task: complete rewrite to 17-section structure with evidence links.

## 6. Incomplete preregistered criteria (current truth)
C1 PASS (formal, n=5 caveat) · C2 pending analysis · C3 pending analysis ·
C4 pending analysis (instrumented) · C5 pending analysis (series exist) ·
C6 PASS pending logit-leg summary · C7 FAIL · C8 FAIL · C9 NOT TESTED ·
C10 BLOCKED on Exp I rerun.

## 7. Missing experiments
Exp I rerun (fix restore bug), G2 rerun (L=2048/direct/logit), H2 shift trace
(queued after low), D-protocol (block×budget×recompute — partial via ablations),
1.7B confirmatory subset (runtime-blocked, documented), Exp B other two traces.

## 8. Known numerical inconsistencies (from audit; remediation fixed in docs)
Crossover L=64 per-token cell (corrected 0.009138); restore share ~92%->90.2%
(corrected). SSD ns/B rates + zlib 0.93x have no stored raw artifact (stdout/
rerun only) — flagged in BENCHMARK_RESULTS; Exp E/J now provide stored rates.

## 9. Unsupported claims (must not appear in final paper)
C2 support-by-inference (superseded by Exp A analysis pending); per-step
quantization tax as measured fact (Exp A/B tiered decode now measures it —
cite those numbers only); decision-compute negligible (now instrumented —
cite measured values only); any LZ4 naming (implementation is zlib/FP16/INT8).

## 10. Hardware/environment limitations
macOS x86_64, no perf counters, APFS warm-cache dominance (F_NOCACHE proxy),
ctx cap 4096 (4096+128 infeasible), 1.7B runtime-infeasible at protocol scale,
Exp I/Greruns + TSan deferred until queue CPU is free (contention avoidance).

## 11. Dependency-ordered execution plan
1. Finish minimalist fig04–07 rerun + inspect (light CPU, now).
2. Paper complete rewrite + related-work/novelty audit (text work, parallel-safe).
3. When queue H2 completes: G2 rerun; Exp I fix + rerun; TSan build/test;
   fresh Release+ASan rebuilds; Exp A/B/C/H2 analysis (C2/C3/C4/C5/C6/C10).
4. Wave-2 figures (A/B/C/H2/I/G2) in blog style; recompute all stats.
5. Independent reproduction subagent audit; fix findings; final report.
