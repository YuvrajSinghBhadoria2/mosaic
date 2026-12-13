# MOSAIC Autonomous Execution Log (completion mission)

## Phase Zero (2026-12-12)
- Inspected repo (not a git repo), queue state (H2-low running, shell 16301),
  artifact inventory, PROJECT_STATUS (stale re C7/C8 — remediation superseded).
- Wrote research/FINAL_PROJECT_STATE.md + AUTONOMOUS_PROGRESS.json.
- Queue sequencing constraint honored: no CPU-heavy work while Exp C/H2 run;
  light figure reruns only. G2 rerun + Exp I fix deferred to post-queue slot.

## Next (in order)
1. Minimalist fig04-07 rerun + inspect.
2. Paper full rewrite + RELATED_WORK_AND_NOVELTY_AUDIT.md (text work).
3. Post-queue: G2 rerun, Exp I fix+rerun, TSan, C2-C6/C10 analyses, Wave-2 figs.
4. Independent reproduction subagent; FINAL_COMPLETION_REPORT.md.

## Minimalist figure pass (2026-12-12)
- Rebuilt fig02-07 to frontier minimalist standard after user inspection of
  Anthropic/TowardsAI references. All six inspected as rendered PNGs.
- Next: paper rewrite (Phase 5), post-queue G2/I reruns + TSan, Wave-2 figs.

## Exp I crash diagnosis (2026-12-12)
- exp_i_run.log: restore get failed seq=0 blk=0 at run_once switch_to(0).
  Root cause: prefill-all loop ends with seq0 active (N=1) and never
  snapshotted; unconditional switch_to(0)+restore() then looks up blocks
  that do not exist in the manager. Fix applied in exp_i_conc.py
  (conditional switch when active != 0). Rerun deferred until remediation
  queue finishes (CPU contention avoidance); command:
  python3 -u benchmarks/exp_i_conc.py --reps 5
- G2 rerun (script already fixed re CSV fieldnames) also deferred post-queue:
  python3 -u benchmarks/exp_g2.py

## Post-queue benchmarks (2026-12-12 evening)
- H2-low + H2-shift complete. Shift: adaptive 12.42s vs SSD 18.59s (0.668x),
  INT8 12.41s, RAM 11.72s (ref); all token-exact.
- G2 rerun complete (exp_g2_20261212_213540): L=2048 replay 61.3s, lossless
  logit diffs 0.0 all methods, no crossover to 2048.
- Exp I run1: truncation bug found by inspection (N=1 generated 8/64 tokens;
  final quanta skipped for last-unfinished seq). INVALID cells superseded.
  Loop fixed (continue with cur), rerun2 launched detached.
- Paper updated with H2-shift + G2 numbers; C10 pending rerun2.

## Completion (2026-12-12 night)
- Post-queue: G2 rerun DONE (54-190x, logit 0.0 lossless); Exp I fix+rerun DONE
  (truncation bug found by inspection, N=1 cells of prior run superseded);
  TSan 68/68 clean; fresh Release + ASan rebuilds 68/68.
- Independent audit round 1: PARTIAL PASS, backbone exact. All findings fixed
  (C10/G2/H2 stale text, Exp C per-budget, ablation wording, zlib provenance,
  caption colors, B-series C5 in analysis json). Round 2: 7 PASS / 1 PARTIAL /
  0 FAIL; sole residual (§1 replay range) fixed, PDF regenerated clean.
- Paper PDF: research/PAPER_DRAFT.pdf (xelatex, 0 missing glyphs).
- FINAL_COMPLETION_REPORT.md verdict: RESEARCH COMPLETE — PUBLICATION
  READINESS NOT ESTABLISHED (C2/C7/C8 FAIL, C9 NOT TESTED remain).

## V1.1 completion (2026-12-13)
- v1.0 frozen: commit 144094b, tag mosaic-v1.0, checksums 180 files, fresh build 68/68.
- Private origin confirmed PRIVATE+empty; NO push performed (awaiting authorization).
- Branch research/v1.1-improvements: Exp D subset, B2 traces, selective quant
  (C7 still FAIL), C8v2 rejected, 1.7B probe, C9 oracle PASS(lossless est.),
  Exp I corrected rerun C10 PASS, fig08/fig09. Commits 587a30b + 545e45b.
- Independent audit round 3: supported; frozen intact; 180/180 checksums;
  sole residual (paper S1 range) fixed + PDF regenerated clean.
- TSan 68/68 clean. Final docs: V1_RELEASE_READINESS.md, V1_1_*.md, FINAL_COMPLETION_REPORT.md (v1.0 verdict stands).

## Push (2026-12-12, authorized)
- origin YuvrajSinghBhadoria2/mosaic PRIVATE empty -> pushed main 144094b,
  v1.1 branch, tag mosaic-v1.0. Verified ls-remote exact. No release created.
