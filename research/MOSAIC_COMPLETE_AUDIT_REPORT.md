# MOSAIC — Complete Codebase Audit Report (forensic, 2026-12-13)

Scope: entire tracked tree at `3ce1dc5` (537 files; ~1,310 lines core C++,
~700 lines Python drivers, 462-line llama.cpp patch). No source modified;
audit branch `research/mosaic-complete-codebase-audit` adds docs only.
Companions: COMPLETE_CODEBASE_INVENTORY, ACTUAL_SYSTEM_ARCHITECTURE,
CODEBASE_BASELINE_TEST_REPORT, MOSAIC_CLAIM_VERIFICATION,
MOSAIC_IMPLEMENTATION_GAP_ANALYSIS, MOSAIC_COMPLETE_ISSUE_REGISTER.

## Executive summary
MOSAIC's core claims survive forensic re-inspection: the block manager,
codecs, controller, both backends, and munmap reclamation are real,
integrated, and measured — on macOS and (tiny-model) Linux. The code is
small, mostly honest, and unusually well-instrumented for a research
prototype. It is **not** production-hardened: SSD metadata handling has a
reproduced crash (AUD-01), restart recovery does not exist (AUD-02), the
C ABI has no exception boundary (AUD-05), and one driver cache invariant
is fragile (AUD-03, suspected). Documentation occasionally ran ahead of
integration (pressure feedback AUD-16; replay labelled adaptive pre-fix).

## Direct answers
1. **What built?** libmosaic (tiers/codecs/controller/SSD) + Torchless driver
   + patched llama.cpp backend with mmap reclamation + orchestrator +
   explorer + figures + deterministic Linux CI.
2. **Genuinely implemented?** Core manager/codecs/controller/SSD IO;
   copy/reclaim/restore; interleaved multi-seq; experiments pipeline.
3. **Integrated into runtime?** Both backends end-to-end (token-exact).
4. **Tested?** 136 C++ checks (+property loop), sanitizers clean, 6 fault
   checks ×2 platforms, smoke, QA 21/21, CI green — executed again this audit.
5. **Independently verified?** Audit rounds 1–10 (append-only record);
   round 10 PARTIAL was honest about labelling/provenance gaps.
6. **Works correctly?** Same-process persistence, lossless paths, reclaim
   accounting (0.999–1.000 vs munmapped), controller budget invariants.
7. **Fails?** Corrupt SSD header → process death (AUD-01, reproduced);
   header fields ignored (AUD-02); restart recovery absent (AUD-02).
8. **Partially implemented?** SSD metadata validation; pressure feedback
   (probe only); llama recompute (absent); concurrent decode (absent).
9. **Only simulated?** Torchless window-zeroing eviction (accounted bytes
   real, RSS not reclaimed — documented in code); policy replay
   cost_adaptive (schedule-aware heuristic, relabelled); explorer "live"
   (recorded artifacts, labelled).
10. **Documented but not implemented?** Pressure-driven adaptation (AUD-16);
    restart recovery where implied; `note_sequence_access` hook (AUD-15).
11. **Still missing?** Header validation+CRC-over-header, restart adoption,
    C ABI exception boundary, concurrent decode design, single-file SSD,
    io_uring, ARM/Linux-full-model validation, fuzz harness.
12. **Fix before further research?** AUD-01/05 (crash), AUD-02 (integrity/
    recovery semantics), AUD-03 (silent-corruption risk), AUD-04 (API
    confusion). All small, localized.
13. **Needs hardware?** ARM64, AVX-512-less gating test (AUD-17), Linux
    full-model (model distribution), n_seq_max>2 stress.
14. **Trustworthy?** For research claims as scoped: **yes, with the AUD-01
    caveat** — do not expose the SSD reader to untrusted files, and do not
    cite recovery/concurrency beyond tested scope. Not production-ready.
15. **Next phase?** Remediation sprint (below), then re-audit.

## Prioritized remediation roadmap (for a future implementation pass)
1. AUD-01+05: validate header (magic+payload-vs-filesize+header CRC), cap
   resize, try/catch at C ABI. Regression tests for header corruption.
2. AUD-02: write true codec into header; validate fields on read; adopt/
   clean orphan .bin on init (or explicit `recover()` API); test restart.
3. AUD-03: mixed-mode driver repro test; recompute `_demoted` from meta at
   decode_tiered entry (defense in depth).
4. AUD-04: rename stub class; AUD-06/07/08 micro-fixes; AUD-09 sysconf
   page size; AUD-10 orchestrator timeout; AUD-11 deterministic explorer.
5. AUD-18: capacity-checked get_block ABI (v2 signature alongside).
6. Re-run sanitizers + full baseline; fresh audit round.

## Addendum (loop iteration 2): AUD-03 resolved to AUD-20
Executed the deferred mixed-mode reproduction: divergence traced to stale
logits on restore when pending=None (new AUD-20, P2 REPRODUCED), not the
_demoted cache. Primed variant is token-exact 16/16. AUD-03 remains
SUSPECTED (invariant fragile by construction, not triggered).

## Phase 9 — self-audit of this audit
- All directories inspected: src, include, python, tests, tools, benchmarks
  (scripts skimmed + key flows read; 264 benchmark files inventoried, not
  line-by-line — historical experiment scripts verified via artifacts+
  rounds 1–10 rather than re-read in full; stated limit).
- Runtime paths traced for both backends; patch read in stored form and
  cross-checked vs llama tree by prior rounds (byte-identical then; tree
  unchanged since except stream fix included in stored patch).
- Tests executed this session: build, unit, ASan, TSan, faults, QA,
  validate, header/truncation/codec/restart repros. Skipped: full
  benchmark reruns, llama rebuild (artifact-verified instead) — disclosed.
- Historical failures intact: C7/C8 FAILs untouched; T5-fail artifact kept.
- Every CONFIRMED issue has file:line + (where claimed) executed repro;
  SUSPECTED items labelled as such (AUD-03/06/08-race/14/17).
- Areas not inspected in depth: vendor/torchless Python runtime internals
  (vendored, patch-only surface verified), figure script internals beyond
  data loaders (QA + spot audits cover), docs prose beyond claim table.

## Counts (final-response summary data)
- Source files inspected line-by-line: 18 C/C++ (3,477 lines) + 3 Python
  runtime files (976 lines) + patch; 87 Python files inventoried, key
  experiment scripts read/skimmmed.
- Issues: P1×2 (AUD-01, AUD-05), P2×4 (AUD-02/03/04/17), P3×6, P4×6, P5×1.
- Tests this audit: 136×3 builds PASS, faults 6/6, QA 21/21, validate PASS;
  repros: 1 crash, 2 integrity defects, 1 safe-false (truncation).

## Addendum (loop iteration 5): convergence check
- Branch integrity re-verified: diff vs research/mosaic-v3 = 8 files
  (7 audit docs + 1 evidence JSON), zero source changes. Baseline re-run:
  136/136 tests, validate PASS, QA 21/21 — unchanged.
- Vendored Torchless Python internals (727 lines: model/engine/ops/
  tokenizer/gguf) skimmed: no MOSAIC references outside patch-marked
  q8lib additions, no subprocess/eval/exec in any runtime Python/C++.
  Byte-identical to upstream (iter. 4) — inspection complete.
- Remaining disclosed limit (unchanged): historical exp_* generator
  scripts inventoried + artifact-audited (rounds 1-10), not line-read;
  marginal value of full re-read assessed low vs risk of churn.
- Audit CONVERGED: iterations 3-5 produced no new defects in shipped
  code paths (1 false positive dispositioned, 1 bug root-caused in
  iter. 2). Issue register AUD-01..20 stands as final.

## Addendum (loop iteration 6): final sweep + convergence
Benchmark pattern sweep (shell/eval/random-seed/hardcoded-path) executed:
no unsafe execution patterns; seeded randomization claims verified in
source; hardcoded /Users/apple model paths recorded as AUD-21 (P4).
Audit converged across iterations 3-6 with no new shipped-code defects
beyond AUD-20 (iter. 2) — register AUD-01..21 is final for this audit.
