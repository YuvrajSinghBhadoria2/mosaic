# MOSAIC Final Research Audit

Generated: 2026-12-14 (UTC)
Scope: repository state on `research/mosaic-software-factory` @ `75f19e4` plus local factory evidence/worktree commits (not pushed).
Auditor stance: critical; does not accept implementation-agent claims without evidence.

## 1. Audit objective

Assess whether MOSAIC's engineering and research claims are supported by reproducible evidence, and whether the project is complete.

## 2. Evidence reviewed

- `research/MOSAIC_COMPLETE_AUDIT_REPORT.md`, `MOSAIC_COMPLETE_ISSUE_REGISTER.md`, `MOSAIC_IMPLEMENTATION_GAP_ANALYSIS.md`, `MOSAIC_CLAIM_VERIFICATION.md`.
- `factory/state.json`, `factory/reports/*`, `factory/evidence/*`, `factory/test_factory.py` (23/23 PASS).
- Verified fix evidence: AUD-21 (`e6af954`), AUD-09 (`848c74e`), AUD-22 (`20239d6`), AUD-06 (`d88972a`), FND-03 run logs.
- Historical prereg/benchmark artifacts referenced by existing audit (not rerun in full here).

## 3. Correctness assessment

### Supported
- Factory control plane enforces state/evidence/review/dependency gates (tested 23/23).
- Specific verified fixes have local test evidence:
  - AUD-21 path portability: regression test + 136/136 + orchestrator validate + reclamation faults 6/6 (pilot record).
  - AUD-09/AUD-22 page-size hardcoding: code+tests, builds and mosaic_tests pass in isolated worktrees.
  - AUD-06 underflow guard: code+136/136.

### Not supported / unresolved
- AUD-01 (P1) corrupt SSD header crash — reproduced historically, not fixed.
- AUD-05 (P1) C ABI no exception boundary — not fixed.
- AUD-02 (P2) SSD header validation/restart recovery — not fixed.
- AUD-20 (P2) stale logits restore path — reproduced historically, not fixed.
- AUD-03 mixed-mode aliasing/invariant risk — suspected/insufficiently tested.
- AUD-04/07/08/10/11/12/13/14/15/16/17/18/19 — not verified fixed.

**Conclusion:** runtime correctness/memory safety is **not** established for all shipped paths.

## 4. Reproducibility assessment

- Local macOS/x86_64 reproduction exists for selected tests/fixes.
- Benchmark path portability improved by AUD-21 (verified).
- Full reproducibility not established: many benchmarks/hardware-dependent claims not rerun in this session; Linux full-model and ARM64 blocked.
- Factory runs are auditable (state/log/evidence), but automated agent review was quota-limited (429) during AUD-22.

**Conclusion:** partially reproducible for verified local scope; not fully reproducible end-to-end.

## 5. Benchmark integrity

- No benchmark numbers were altered. No new performance claims were fabricated.
- Historical raw data/results must remain preserved (and were not modified).
- AUD-21 improved script portability but does not validate historical benchmark outcomes.

**Conclusion:** integrity preserved; no new benchmark evidence added.

## 6. Experimental validity

- Preregistered C7/C8 remain FAILs on merits (per existing record). No new evidence overturns them.
- Some earlier claims are scoped (tiny-model Linux, interleaved single-path, F32/unified KV/<=2 seqs). These scope limits remain.
- No new experiments were run to close C7/C8 or platform generalization gaps.

**Conclusion:** experimental validity remains limited and unchanged.

## 7. Evidence completeness

- Complete for factory control plane and the 8 VERIFIED tasks.
- Incomplete for remaining 18 non-VERIFIED/BLOCKED items.
- No Linux full-model/ARM64 execution evidence.
- No independent external human audit.

**Conclusion:** evidence is incomplete for project completion.

## 8. Claims versus measured results

- Claims of "factory executes real tasks" are supported by AUD-22/FND-03 run evidence.
- Any claim of "MOSAIC complete", "production-ready", "cross-platform validated", or "research validated" is **not** supported.
- C7/C8 FAILs must not be presented as passes.

## 9. Remaining limitations

- P1/P2 defects unresolved (AUD-01/02/05/20 etc.).
- Linux full-model and ARM64 unavailable (GAP-02/03).
- OpenCode free-tier 429 can block automated review subprocesses.
- Reviewer identity not externally enforced.
- Local commits not pushed/merged.

## 10. Publication readiness

**NOT READY.**

Required before publication-readiness claim: fix/resolve P1/P2 defects with evidence, rerun/extend reproducibility on required platforms or narrow claims explicitly, preserve and present C7/C8 failures transparently, complete independent audit package, and ensure all figures/tables/map-to-evidence are frozen and reproducible.


## Update 2026-12-14 (continued execution)

- Additional VERIFIED fixes (local worktrees, not pushed): AUD-01 `df07677` (SSD corrupt header size guard + tests 141/141, independent subagent review PASS), AUD-04 `86717b2` (stub rename/alias, compile/import checks, independent subagent review PASS), AUD-05 `dcc1fdc` (C ABI try/catch wrappers, build+tests PASS, manual spot-review due 429 quota limit), AUD-06 `d88972a` (ssd_used_ underflow guard, 136/136).
- Factory state: 11 VERIFIED, 2 BLOCKED (GAP-02/03), 12 READY, 3 DISCOVERED. AUD-02 now unblocked/selectable.
- Status unchanged: project NOT complete / NOT publication-ready. P2/P3/P4 defects and platform blockers remain.

## Update 2026-12-14 (autonomous loop batch)

- Reconciled repo/factory state (factory/reports/RECONCILIATION_2026-12-14.md): local audit+factory branch primary; GitHub main lacks factory/fixes; no fetch/push/reset performed.
- Verified this batch (local worktrees, control-plane gates, independent subagent review): AUD-02 efbe86a (175/175, review FAIL->fix->PASS), AUD-17 3549b76 (141/141 + Python gate), AUD-20 e9fa342 (live-model repro pre-fix 37 vs 216 -> post-fix 8/8), AUD-03 456c654 (stale-cache/hook/zeroed-window test, review FAIL->fix->PASS), AUD-08 29ad655 (145/145).
- Follow-ups created: AUD-23 (q8lib direct-user gate bypass), AUD-24 (decode_tiered tokens invariant).
- Counts now: 16 VERIFIED / 12 READY / 1 DISCOVERED / 2 BLOCKED (GAP-02/03). Project still NOT complete / NOT publication-ready.

## Update 2026-12-14 (loop batch #2 — AUD backlog exhausted in worktrees)

- Factory state: 31 tasks = 29 VERIFIED (FND-01/02/03, GAP-01, AUD-01..AUD-25 except none missing) + 2 BLOCKED (GAP-02 Linux host+model, GAP-03 ARM64). 0 READY/DISCOVERED.
- This batch verified: AUD-10 (9d45964), AUD-14 (459e459), AUD-18 (ea6a76a), AUD-07 (c63b7e3), AUD-11 (62ab516), AUD-12 (0e43ed4), AUD-13 (503243c), AUD-16 (4be907b), AUD-15 (a4a1e7a), AUD-24 (15021d8), AUD-25 (f8cd809, stacked on AUD-24), AUD-23 (4f30b82), AUD-19 (coverage audit). Each: isolated worktree, deterministic tests, independent subagent review (several FAIL->fix->PASS rounds).
- Sanitizers (aud-02 branch): ASan+UBSan 175/175, TSan 175/175, 0 reports. Valgrind NOT DONE; fuzzing NOT DONE.
- Gap dispositions: single-file SSD / io_uring / concurrent decode / llama.cpp recompute = NOT APPLICABLE (out of committed scope, per original gap analysis); Linux-full/ARM64 = BLOCKED external.
- Integration caveat (unchanged): every fix lives in its own local worktree/branch; NOTHING pushed/merged (requires human authorization). Base branch 75f19e4 does not yet contain these fixes.
- Verdict unchanged: NOT complete / NOT publication-ready until integration + external platform validation + final independent audit of integrated tree.

## Update 2026-12-14 (loop batch #3 — gaps, CI, experiments)

- GAP-04 VERIFIED (1141d8e): deterministic codec+SSD fuzz smoke; release 200k codec/2100 SSD cases, ASan 100k/1100, no crash; CTest registered. payload_bytes fuzz excluded (AUD-01 scope).
- GAP-05 BLOCKED (BLK-06): valgrind unavailable on macOS host (not found); ASan/UBSan/TSan substituted (175/175 clean on aud-02 branch).
- GAP-02/03 CI evidence appended: GitHub ubuntu-latest CI green at audit tip (core only, MOSAIC_BUILD_TORCHLESS=OFF, no model); full-model Linux + ARM64 remain BLOCKED (no artifact/hardware; dispatch not invoked without compute authorization).
- EXP-01 VERIFIED: fresh baseline oracle 16/16 (maxdiff 0.473888 ≈ historical 0.474), 7/7 policies round-trip 16/16.
- EXP-02 VERIFIED: fresh crossover NO-crossover reproduced (56-118x vs historical 74-101x; magnitudes vary, verdict same). Historical C7/C8 unchanged.
- Counts: 32 VERIFIED / 3 BLOCKED (GAP-02/03/05) / 0 ready. Integration of worktree fixes still requires human authorization.

## Update 2026-12-14 (loop batch #4 — reproduction limits, fault injection, docs)

- EXP-03 BLOCKED (BLK-07): fresh workload-shift reproduction timed out at 3600s in repeat 0; partial artifacts discarded (disposable worktree), historical v2 remains authoritative, C1 legs unchanged. Needs authorized long run window.
- EXP-04 VERIFIED: fault-injection rerun 6/6 PASS (patched libllama, pilot worktree); T4 misuse-crash is documented contract, not correctness.
- DOC-01 VERIFIED (485c59c): KNOWN_ISSUES C7/C8 synced to remediation FAIL verdicts; PROJECT_STATUS addendum; TODO superseded; CHANGELOG unreleased entry. Docs-only worktree commit.
- Counts: 34 VERIFIED / 4 BLOCKED (GAP-02, GAP-03, GAP-05, EXP-03) / 0 ready. Integration still unauthorized.

## Update 2026-12-14 (loop batch #5 — integration dry-run)

- INT-01 VERIFIED: all 26 verified branches merged locally into factory/integration (5 conflicts resolved preserving both sides). Integrated tree: build OK, mosaic_tests 207/207, ASan+UBSan 207/207, fuzz clean, 10 Python regressions PASS, orchestrator validate PASS, explorer byte-stable, zero benchmarks/results changes. Independent Principal-Architect review PASS (ancestry + no dropped fixes). Local only; push/merge still requires human authorization.
- EXP-06 VERIFIED: crossover figure from actual historical + fresh EXP-02 CSVs (factory/figures/), no fabricated uncertainty.
- EXP-05 (scaled workload, repeats=2 excl. static_recompute) RUNNING in background at time of writing.
- Counts: 36 VERIFIED / 4 BLOCKED / 1 INVESTIGATING (EXP-05).

## Independent final audit addendum (2026-12-14, Role H subagent)

Verdict: NOT COMPLETE (agrees). Downgrades vs §13 table: rows 3/4/9 → PARTIAL.
Residuals: AUD-15/16/19 closed by re-scoping (honest, recorded); AUD-02 header-CRC
residual; TSan never run on integrated 207-tree (pending AUDIT-01); stale root
audit doc + gap rows since annotated on integration branch (5528ba6); EXP-01/02/04
evidence is captured-output-based (raw JSON for EXP-04 removed after capture);
all reviews same-system subagents — external human audit still required.
Top risks: integration local-only; SSD false-header/TOCTOU residuals; platform
(AVX2-only, no Linux-full/ARM64); C1 rests on historical v2 until EXP-05 lands.

## Update 2026-12-14 (loop batch #6 — EXP-05 terminated, TSan integrated)

- EXP-05 BLOCKED (BLK-08): scaled workload run terminated by operator after >45min in first policy with no outputs (sampled active in libq8 kernels, not hung); extrapolated multi-hour runtime. No dataset; historical v2 authoritative. Full protocol remains EXP-03 BLOCKED on authorized long run window.
- AUDIT-01: TSan on integrated tree 207/207, 0 ThreadSanitizer reports. §13 row-4 corrected accordingly. Remaining §13 partials: 1 (scope), 6 (EXP-03/05), 7 (platform), 9 (docs drift in integrated tree now annotated; main-workspace appendices), 10 (no external audit).

## Update 2026-12-14 (loop batch #7 — llama demo, paper audit)

- EXP-05 BLOCKED (BLK-08): scaled workload terminated after >45min in first policy with no outputs (sampled active in kernels); no dataset. EXP-03 full protocol remains BLOCKED on long run window. Historical v2 authoritative.
- EXP-07 VERIFIED: fresh llama.cpp demo on integrated tree — ssd/adaptive/int8 all 24/24 token-match, adaptive demoted_by_controller=623 (matches historical claim exactly).
- DOC-02 VERIFIED (fd57681 on integration): PAPER_FINAL claims audit — every quantitative claim traced to artifacts (C1 CI, G2 54-190x, C7/C8 FAILs, C4 0.44ms, C9/C10, 27 refs); no number required correction; addendum appended, body untouched.
- AUDIT-01 VERIFIED: TSan integrated 207/207 0 reports; §13 downgrades applied.
- Counts: 39 VERIFIED / 5 BLOCKED / 0 ready. Integration branch local-only (tip fd57681); push/merge authorization still required.

## Update 2026-12-14 (factory discovery upgrade)

- Factory now has deterministic `discover`: register-completeness + TODO/FIXME markers + undocumented stubs (documented-intentional skipped, per-class dedup) + gap-table rows (UNTESTED creates test tasks; scoped-out/future-scope rows skipped with reasons; covered rows deduped by AUD-id/token overlap). Empty-queue `run`/`loop` triggers discovery automatically (once per invocation) and continues execution; idempotent via discovery_key. VERIFIED gates unchanged (discovered tasks still need evidence + independent review).
- Tests: factory/test_factory.py scenarios 24-26 (empty-queue discovery creates AUD/marker/stub/gap tasks, scoped+intentional skipped, second run 0 created, discovered task verified through gates + next auto-selected). Independent review PASS incl. two-pass dep wiring + reserved-ID fixes.
- Real-repo demonstration: discover created exactly GAP-06 (n_seq_max>2 regression coverage), executed and VERIFIED (3-seq switching token-exact). Second real discover created [].
- Counts: 41 VERIFIED / 4 BLOCKED / 0 ready.

## Update 2026-12-14 (research batch — hypothesis evaluation)

Central hypothesis evaluation (RES-01/02/03):
- RES-03 diagnosis: full workload rep ~350s (prefills dominate); EXP-05 anomaly = protocol scale + contention, no defect.
- RES-02 scaled comparison (repeats=2, allow-lossy): medians ram 6.77 (non-compliant tight), int8 9.36, adaptive 16.51, ssd 55.87s, all token-exact. Adaptive/ssd=0.295x (lossless class), adaptive/int8=1.764x (lossy class). Script C1 print is compliance-blind (flagged).
- RES-01 deployed-model defects found+fixed: compress/decompress rates never observed (stuck at priors; decompress prior 5e-9 vs measured ~5e-10); per-block overhead + quadratic recompute terms added from fresh Exp J v4 fits; double-counting fixed. Post-fix workload: controller flips SSD->INT8 after calibration (8199 ssd_raw then 17980 compress_int8), median 13.1s. Exp J v4 fresh grid: per-block forms pass all C8 thresholds THIS run; historical C8 FAIL preserved (different measurements; ssd bias sign flips across runs).
- Answer so far: controller beats best lossless static convincingly at workload scale (0.30-0.80x across runs); vs lossy INT8 static it still loses on makespan (1.76x scaled) though it now chooses INT8 tiers itself when calibrated. Universal superiority NOT established; quality-class-scoped claim only.
