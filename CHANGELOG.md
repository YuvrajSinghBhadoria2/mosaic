# MOSAIC — Changelog

## Unreleased — factory remediation program (2026-12-14, local branches only)
- NOT a release: verified fixes live in isolated local worktrees pending
  authorized integration (AUD-01..25, fuzz harness GAP-04). No version bump,
  no tag move (`mosaic-v1.0` frozen). Summary: SSD header validation +
  restart recovery, C-ABI exception/capacity/geometry hardening, driver
  restore/logits/tiered invariants, SIMD gates, page-size portability,
  orchestrator timeouts, explorer byte-stability, docs corrections.
  Evidence: `factory/state.json`, `factory/evidence/`.

## Iteration 3 — Experiments + release (2026-12-12)
- Workload-shift Exp H v1 (5×7): adaptive 4.131s vs SSD 3.738s (C1 FAIL vs
  lossless-compliant; diagnosed O(n²) controller rescan).
- Controller v2 single-pass ranking + RAW fast path; Exp H v2: adaptive
  3.334s vs SSD 4.149s (C1 PASS lossless-compliant 0.80×; still 1.96× vs
  lossy INT8 1.700s). All policies token-exact 64/64 both versions.
- Exp G crossover: replay 73–101× slower than SSD restore, L=64–1024 (no crossover).
- Ablations: block size 8–64, budget 15–100% (all token-exact).
- Gates: fresh clean build 68/68; ASan+UBSan 68/68. SSD caches cleaned (984 MB).

## Iteration 2 — Core + integration (2026-12-12)
- C++17 core (block manager, tiers, codecs, cost model, controller, probes),
  68 tests pass; vendored Torchless + KV-accessor patch; Python driver;
  baseline oracle agreement 12/12.

## Iteration 1 (Phase 0)
- Project scaffold created in isolated workspace; upstream Torchless untouched.
- Phase 0 audit docs: docs/PROJECT_STATUS.md, docs/docs/TODO.md, docs/DECISIONS.md, EXECUTION_LOG.md,
  docs/KNOWN_ISSUES.md, docs/HARDWARE.md, docs/REPO_AUDIT.md, docs/ARCHITECTURE.md.
- Backend decision: Torchless vendored + KV-accessor patch (DECISIONS D1).
