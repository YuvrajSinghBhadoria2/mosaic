# MOSAIC Final Project Completion Report

Generated: 2026-12-14 (UTC)
Branch: `research/mosaic-software-factory` @ `75f19e4f29b0ac97c74ed57fec36588e35dd9cdb` (factory/ untracked; no push/merge)
Frozen tag: `mosaic-v1.0` = `144094beb72e4b574829a01dfb143e0a4b8b8671` (intact)
Authoritative factory state: `factory/state.json`

## Executive verdict

**NOT COMPLETE.**

MOSAIC has a real, tested factory control plane and real verified fixes for a subset of issues, but the full project is not complete. Actionable engineering defects remain (including P1 memory-safety/crash defects AUD-01/AUD-05 and confirmed P2 defects), research claims remain limited by preregistered C7/C8 FAILs and environment-blocked validation (Linux full-model, ARM64), and no independent external audit/publication package has been finalized.

## Status summary (factory state, updated 2026-12-14)

| Status | Count | Items |
|---|---:|---|
| VERIFIED | 11 | FND-01, FND-02, FND-03, GAP-01, AUD-01, AUD-04, AUD-05, AUD-06, AUD-09, AUD-21, AUD-22 |
| BLOCKED | 2 | GAP-02 (Linux host+model artifact), GAP-03 (ARM64 hardware) |
| READY (actionable) | 12 | AUD-02, AUD-07, AUD-08, AUD-10, AUD-11, AUD-12, AUD-13, AUD-14, AUD-15, AUD-16, AUD-17, AUD-18, AUD-20 (see state.json for exact) |
| DISCOVERED (deps unmet) | 3 | AUD-03, AUD-19, (others per state) |
| NOT DONE / NOT STARTED | 15 | all non-VERIFIED AUDs/GAP-02/03 |

## Completed / VERIFIED work (evidence-backed)

- **FND-01** Factory persistent state core + atomic store — VERIFIED. Evidence: `factory/test_factory.py` 23/23 PASS; control-plane validate PASS.
- **FND-02** Factory CLI + generated reports — VERIFIED. Evidence: CLI exercised, reports generated, tests/validate PASS.
- **FND-03** Factory self-validation in disposable project — VERIFIED. Real `run` execution: deterministic self-tests executed in disposable context; first run blocked by real worktree/untracked-factory diagnosis, fixed, rerun verified. Evidence: `factory/evidence/FND-03/`.
- **GAP-01** Gap analysis reconciled — VERIFIED. `research/MOSAIC_IMPLEMENTATION_GAP_ANALYSIS.md` updated with AUD-20/AUD-21/AUD-09/AUD-22/factory rows; historical facts preserved. Evidence: diff + validate.
- **AUD-01** Corrupt SSD header kills process — VERIFIED. Local commit `df07677` (worktree). Payload size validated against file size + 64MiB cap + overflow guard before resize; regression tests for huge/truncated payload_bytes. 141/141 PASS. Independent subagent review PASS.
- **AUD-04** LlamaCppBackend stub rename — VERIFIED. Local commit `86717b2` (worktree). Renamed stub to `LlamaCppBackendStub`, kept deprecated alias, updated smoke_adapter; py_compile/import checks PASS. Independent subagent review PASS.
- **AUD-05** C ABI exception boundary — VERIFIED. Local commit `dcc1fdc` (worktree). try/catch wrappers on extern C API entries; deterministic build+tests PASS. Review limitation recorded (429 blocked automated reviewer; manual spot-review).
- **AUD-06** SSD used-bytes underflow guard (promote_to_ram) — VERIFIED. Local commit `d88972a` (worktree). Build + `mosaic_tests` 136/136 PASS.
- **AUD-09** Linux page size hardcoded 4096 in pressure monitor — VERIFIED. Local commit `848c74e` (worktree). `sysconf(_SC_PAGESIZE)` fix + regression test; 138/138 PASS.
- **AUD-21** Hardcoded /Users/apple model paths — VERIFIED. Local commit `e6af954` (pilot worktree). Regression test + 136/136 + orchestrator validate + reclamation faults 6/6 PASS.
- **AUD-22** hwinfo memcpy-touch stride hardcoded 4096 — VERIFIED. Local commit `20239d6` (worktree). Real `opencode run` agent changed code; deterministic build+tests rc=0; independent review PASS (automated review blocked by provider 429, fallback documented). Evidence: `factory/evidence/AUD-22/`.

## Remaining actionable engineering work (NOT DONE)

### P1 (highest risk)
- **AUD-01** — VERIFIED (df07677).
- **AUD-05** — VERIFIED (dcc1fdc).
- **AUD-02** SSD header fields never validated; no restart recovery — READY (deps now satisfied). Not fixed.

### P2
- **AUD-03** Mixed-mode KV cache aliasing / stale logits (AUD-20 related) — DISCOVERED/SUSPECTED; AUD-20 READY.
- **AUD-07** Silent self-assign in copy_block — READY.
- **AUD-08** Lock scope / recompute callback race + alignment check ordering — READY.
- **AUD-12** Silent geometry defaults in C ABI — READY.
- **AUD-17** AVX2/F16C/FMA not gated at driver start — READY (untestable on non-AVX2 machine here).
- **AUD-20** Restore stale logits when pending=None — READY, REPRODUCED.

### P3/P4/P5
- AUD-04 stub ambiguity, AUD-10 orchestrator timeout, AUD-11 explorer non-determinism, AUD-13 dead code/latent OOB, AUD-14 INT8 scale unvalidated, AUD-15 empty hook, AUD-16 pressure monitor no consumer, AUD-18 C ABI buffer-size contract, AUD-19 missing tests.

## Blocked (genuine external blockers)

- **GAP-02** Linux full-model validation — BLOCKED. Missing: Linux host + model artifact/access. CI tiny-GGUF evidence exists but does not satisfy full-model claim.
- **GAP-03** ARM64 validation — BLOCKED. Missing: ARM64 hardware; Torchless kernel is AVX2-only.

## Autonomous factory status

- Real `factory run` command implemented and demonstrated (OpenCode CLI agent execution + deterministic verification + bounded retries + review gate + state/checkpoints).
- Limitation: OpenCode free-tier quota hit 429 during automated review calls; review fallback required. Reviewer identity not externally enforced.
- Factory can continue bounded local work via `python3 factory/factory.py run --once --task <ID>` / control-plane workflow.

## Safety/compliance

- No push/merge/force-push/release/paper submission.
- No paid APIs/models/cloud used.
- `mosaic-v1.0` and historical evidence/results preserved.
- Isolated worktrees/branches used for code fixes.

## Final project status

**NOT COMPLETE / NOT PUBLICATION-READY.** Core runtime has verified local fixes for 4 code issues and a working factory, but major P1/P2 defects, research validation gaps, and environment-blocked platform claims remain unresolved.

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

## Completion-criteria checklist (mission §13, evidence-backed)

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Original architecture/objectives implemented to committed scope | PARTIAL | Core tiers/controller/backends exist+tested on integrated tree (207/207); llama recompute/concurrent/io_uring/single-file OUT of committed scope (gap analysis) |
| 2 | All audit findings dispositioned | DONE* (worktrees) | AUD-01..25 VERIFIED; *AUD-15/16/19 closed by honest re-scoping (deprecated hook / sampled-only pressure / coverage audit), AUD-02 residual: no header CRC + TOCTOU (review-recorded) |
| 3 | All implementation gaps dispositioned | PARTIAL | Dispositions in factory state; integrated-tree gap doc lacked GAP-04/05 rows (AUDIT-01 fix); 3 gaps remain external-blocked |
| 4 | Core memory-tier operations correct | PARTIAL | 207/207 integrated release + ASan/UBSan integrated; TSan on integrated tree 207/207 0 reports (AUDIT-01, 2026-12-14); valgrind still not run (BLOCKED GAP-05) |
| 5 | Adaptive controller claims honestly evaluated | DONE | Historical: 0.80x vs lossless PASS-leg, FAIL vs lossy INT8; C7 FAIL; C8 FAIL — all preserved, none upgraded |
| 6 | Original experiments reproduced or limits documented | PARTIAL | EXP-01 baseline ✓, EXP-02 crossover ✓, EXP-04 fault injection ✓; EXP-03 full workload-shift BLOCKED (timeout), EXP-05 scaled running |
| 7 | Correctness/reliability/performance tests pass | PARTIAL | macOS suites pass (207 + python regressions + sanitizers + fuzz); Linux-full/ARM64 not run |
| 8 | External validation gaps explicit | DONE | GAP-02/03/05 BLOCKED with exact missing resources; CI evidence scoped honestly |
| 9 | Docs match implementation | PARTIAL | DOC-01 synced 4 docs; root ../docs/FINAL_RESEARCH_AUDIT.md in integrated tree still stale pre-remediation (AUDIT-01 annotation); main-workspace final reports corrected by appendices |
| 10 | Independent final audit confirms status | PARTIAL | Role-H subagent audits per-fix + INT-01 integration PASS; no external human audit; publication NOT established |

Overall: NOT COMPLETE (criteria 1/3/4/6/7/9/10 partial per independent final audit 2026-12-14). Remaining local items: TSan-on-integrated, stale-doc annotation (AUDIT-01); external: GAP-02/03/05, EXP-03 window, integration authorization.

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
