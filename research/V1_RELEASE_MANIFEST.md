# MOSAIC v1.0 — Release Manifest (frozen baseline)

Date: 2026-12-12. Baseline commit: this commit (Git tag `mosaic-v1.0` points here;
see `git log -1` / `git show mosaic-v1.0`). No v1.0 evidence may be modified after
this freeze — improvements land on branch `research/v1.1-improvements` only.

## Verified at freeze
- Fresh Release build (clean dir): PASS; test suite **68/68**; ASan+UBSan 68/68;
  TSan 68/68 (0 race reports) — see `research/ENGINEERING_VALIDATION.md`.
- Paper: `research/PAPER_DRAFT.md` + `PAPER_DRAFT.pdf` (6 pp., 0 glyph errors).
- Figures: 14 manifests (9 final + 4 architecture + cover), QA 14/14 PASS
  (`research/figures/FIGURE_QA_REPORT.md`, `FIGURE_PROVENANCE.json`).
- Raw data: 180 checksummed artifacts in `research/V1_RELEASE_CHECKSUMS.txt`
  (135 result CSVs + JSONs incl. decision logs, paper, sources).
- No GPU, no network required for build/tests; model GGUF referenced by path
  (not vendored; sha256 in PAPER §16 / results JSONs).

## Criteria summary (see MATRIX/STATISTICAL_VALIDATION for evidence)
C1 PASS (formal) · C2 FAIL · C3 PASS · C4 PARTIAL · C5 PASS · C6 PASS ·
C7 FAIL · C8 FAIL · C9 NOT TESTED · C10 PASS.
Verdict: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.

## Release contents
Source (`include/`, `src/`, `python/`, `tests/`, `tools/`, `vendor/torchless/`
with patch note), experiments (`benchmarks/*.py`, `benchmarks/results/`),
figures + scripts (`research/figures/`), paper + audits + matrices
(`research/`), docs (`docs/`). Excluded by `.gitignore`: build dirs, `*.dylib`
build copies (regenerated per BUILD.md), `__pycache__`, downloaded Gutenberg
dataset (re-fetched hash-verified by script), SSD caches.

## Private push status
No remote was configured at freeze time and no push was performed.
See `research/PRIVATE_RELEASE_READINESS.md` for the exact authorized commands.
