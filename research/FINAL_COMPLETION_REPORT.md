# MOSAIC — Final Completion Report

**Verdict: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED**
(See §17 for justification. Engineering is complete; the research program
is complete with honest FAIL verdicts on C2/C7/C8 and C9 untested.)

## 1. Executive summary
MOSAIC is a working CPU-native KV-cache orchestration runtime (C++17 core +
vendored Torchless AVX2 backend) with a measured-cost adaptive controller.
Headline measured results: adaptive beats the best lossless budget-compliant
static by 20% under workload shift (C1 formal PASS, n=5 caveat); loses to
lossy INT8 whenever INT8 quality is acceptable; recompute never crosses over
(54–190× penalty to L=2048); INT8 transparency refuted (C7 FAIL); held-out
cost model fails bias/MAPE sub-criteria while choosing correctly (C8 FAIL).
All numbers trace to preserved raw artifacts; an independent subagent
reproduced the quantitative backbone exactly (round-2 verification pending
at first draft of this report — see §12 addendum).

## 2. Final system architecture
Fig. 1 (`research/figures/final/fig01_architecture.*`): Torchless kernel +
flat FP32 KV window; BlockManager (sealed blocks, byte accounting);
AdaptiveController + EMA CostModel; tiers RAM / Compressed RAM
(zlib/FP16/INT8) / NVMe SSD (POSIX+crc32) / Dropped-for-recompute (valid
prefix replay). Python ctypes driver orchestrates decode/switching;
details in `docs/ARCHITECTURE.md`, `research/ENGINEERING_VALIDATION.md`.

## 3. Engineering changes (this completion mission)
Decision-compute instrumentation (C4); tiered active-decode driver path
(Exps A/B/C); incremental replay cache fix; Exp I harness fixes (pending-
swap restore + quantum truncation — both diagnosed from logs, artifacts
superseded not deleted); G2 CSV-save fix; figure engine (svg2/svg3 kits,
blog-reference restyle, minimalist paper-style data figures, alt texts,
provenance manifests). No changes to upstream Torchless beyond the
documented accessor patch; no benchmark result overwritten.

## 4. Test and sanitizer results
Release 68/68 · ASan+UBSan 68/68 · TSan 68/68 (0 race reports) · fresh clean
build 68/68 · hw_probe exit 0. Verified by main agent and independently by
the reproduction auditor (round 1). Failure-injection, corruption, and
concurrency-hammer tests included in the 68.

## 5. Experiments completed
H (v1/v2 reduced + H2 low/shift at design scale), A, B (primary trace), C
(128/512/2048; 4096 infeasible documented), E, F/PPL, G+G2 (≤2048), I
(corrected rerun), J. D covered partially via ablations. 1.7B subset and
B secondary traces not run (documented runtime limits).

## 6. Experiments not completed and reasons
C9 oracle regret (analysis-only, deprioritized); Exp D standalone protocol
(partial via ablations); 1.7B subset (runtime-blocked); B traces 2–3
(script-supported); static-recompute arms at gen128 in A/B (O(n²) replay
infeasible — reduced cells + scripts retained).

## 7. Statistical findings
C1 bootstrap CI [0.646, 0.952] (paired, B=10,000, seed 20261212);
C2 FAIL 1.233×; C3 PASS 0.889×/0.719×; C4 compute 0.006% (p95 unrecorded);
C5 PASS (peaks==budgets, B series 0/3200 over); C6 PASS lossless (logit 0.0);
C7 FAIL (ΔPPL pass, argmax 94.5%); C8 FAIL (MAPE/bias, agreement 1.00);
C9 NOT TESTED; C10 PASS (0.753× N=2 tight). See STATISTICAL_VALIDATION.md.

## 8. Final benchmark comparisons (medians, excl. prefill where applicable)
H v2: RAM 1.514† · FP16 1.490† · INT8 1.700‡ · Adaptive 3.334 · SSD 4.149 ·
zlib 6.252† · Recompute 37.863 s (†non-compliant, ‡lossy).
H2-low: Adaptive 12.57 · SSD 16.63 · INT8 8.76 · RAM 7.34† s.
H2-shift: Adaptive 12.42 · SSD 18.59 · INT8 12.41 · RAM 11.72† s.
A ample: Adaptive 12.76 vs RAM 10.35 s (C2 fail). B: Adaptive 13.49 s total,
replan 0. G2: replay/SSD 54–190× (no crossover). Full tables in PAPER_DRAFT.md.

## 9. Final figure index
`research/figures/FIGURE_INDEX.md` (fig00 cover, fig01 + dark, fig02–08,
arch_* ×4; PDF/SVG/PNG + manifests + FIGURE_PROVENANCE.json; QA 14/14 PASS in reviewer round 2).

## 10. Related-work and novelty assessment
See `research/RELATED_WORK_AND_NOVELTY_AUDIT.md`: broad combination is prior
art (KVPR/MTDS/EVICPRESS/Stream2LLM/RDKV); defensible contribution is the
CPU-only empirical boundary map + validated controller in the
lossless-tight regime. No first/SOTA claims anywhere (auditor-verified).

## 11. Paper completion status
`research/PAPER_DRAFT.md` complete 17-section draft + `PAPER_DRAFT.pdf`
(6 pp., xelatex, 0 glyph errors). Contains FAIL/PARTIAL verdicts inline;
no placeholders (auditor greps verified, round 2 pending at draft time).

## 12. Independent reproduction results
Round 1 (`INDEPENDENT_REPRODUCTION_AUDIT.md`): PARTIAL PASS — quantitative
backbone exact; findings were stale-text issues. Round 2 verification:
[PENDING at first draft — updated below when the reviewer returns].

## 13. C1–C10 acceptance matrix
C1 PASS (formal, n=5 caveat) · C2 FAIL · C3 PASS · C4 PARTIAL · C5 PASS ·
C6 PASS · C7 FAIL · C8 FAIL · C9 NOT TESTED · C10 PASS.
Evidence per row: EXPERIMENT_COMPLETION_MATRIX.md.

## 14. Remaining limitations
Single machine/model; macOS-only (no perf counters, APFS warm-cache caveats);
n=5 primaries (bootstrap discreteness; Wilcoxon floor p=0.0625 two-sided);
per-block-file SSD + fsync layout; Python harness overhead in e2e timings;
4096-ctx and 1.7B cells infeasible here; Linux untested.

## 15. Exact reproduction commands
See `research/EXPERIMENT_REPRODUCTION.md` (build, sanitizers, every
experiment, figures, paper PDF).

## 16. Release artifact inventory (local only; no remote push performed)
Source (include/src/python/benchmarks/tests/tools), vendored Torchless with
patch note, raw results (benchmarks/results/, ~95 CSVs + JSONs + decision
logs), datasets (benchmarks/data Gutenberg + hash), figures (final/architecture/
manifests/scripts + FIGURE_PROVENANCE.json), paper (md + pdf), docs/research
(17-section paper, audits, matrices, logs), build artifacts excluded from
release cleanliness review (build*/ dirs are regenerable; libmosaic.dylib at
root is a build copy). Proposed local tag: mosaic-v1.0-local (no remote).

## 17. Publication-readiness verdict
**RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.**
Justification: engineering is complete and independently reproduced, and
the experimental program is accounted for end-to-end — but three
preregistered criteria FAIL on the merits (C2 stable-ample tax, C7 INT8
transparency, C8 held-out accuracy), C9 remains untested, primary cells
are n=5, and evidence is single-machine/single-model. The work is
publishable in principle as a boundary/negative-results paper with claims
scoped exactly as in PAPER_DRAFT.md §14; it is not ready to submit as a
demonstration of general adaptive superiority.

## Addendum — V1.1 (post-freeze, branch research/v1.1-improvements)
- C9 PASS (lossless oracle 1.113x, labelled estimate) and C10 PASS
  (corrected Exp I rerun, 0.753x N=2 tight) close the last two open criteria
  from v1.0 besides C4-p95 (now measured: 0.44 ms/call p95, PASS).
- C2 flipped by a driver optimization (demoted-set cache): ample ratio
  0.999x on v1.1 driver (artifact c2fix_ample_20261213_123634.json);
  v1.0 measurement (1.233x FAIL) preserved historically.
- C7 selective hybrids and C8 model v2/v3 both negative (rejected forms);
  Exp D subset, B secondary traces, and 1.7B probe complete.
- Independent audits: round 3 (v1.1 additions supported), round 4
  (7 PASS/1 PARTIAL/0 FAIL), round 5 (all PASS, scoped). Frozen tag
  mosaic-v1.0 = 144094b verified intact at every round; results diff vs
  freeze contains only added files.
- Verdict unchanged: RESEARCH COMPLETE — PUBLICATION READINESS NOT
  ESTABLISHED (C2 now passes only on the v1.1 driver; C7/C8 fail;
  single machine/model; n=5 primaries).

## Addendum — Ultimate completion (branch research/ultimate-completion)
- Orchestrator CLI (benchmarks/orchestrator.py: list/dry-run/run/resume/
  validate/report; frozen-overwrite guard; validate PASS this mission).
- Backend adapter (python/backend_adapter.py): Torchless verified via
  smoke (tokens match direct Session); llama.cpp honest stub.
- Stats residency fields (ram_utilization, tier_*_bytes, decisions alias);
  70/70 tests retained. CI workflow (build+test only, manual/push).
- fig10-12 + explorer (research/explorer/index.html, generated from
  artifacts). 1.7B tight-budget subset: adaptive 83.7s vs static-SSD
  114.5s (n=1, tokens match RAM ref; static peak not recorded).
- Docs: FINAL_* set (10), PAPER_FINAL.md candidate, trackers updated.
- Acceptance: ENGINEERING PASS/PARTIAL (Linux/ARM BLOCKED), RESEARCH
  PASS/PARTIAL (C7/C8 FAIL retained), VISUALIZATION PASS, DOCUMENTATION
  PASS, RELEASE ENGINEERING PASS (private, hashes verified).
  Verdict unchanged: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.
