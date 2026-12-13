# MOSAIC — V1.0 Release Readiness + V1.1 Status

Date: 2026-12-12. Repository: local git (initialized this mission; no remote
push performed).

## 1. Frozen v1.0 commit and tag
- Commit `144094b` "mosaic-v1.0: frozen research baseline" (383 files).
- Annotated tag `mosaic-v1.0` -> 144094b (verified by independent audit:
  checksums 180/180 match, paper/figures/raw data intact,
  `git diff mosaic-v1.0 HEAD -- benchmarks/results/` shows only ADDITIONS).
- Manifest: `research/V1_RELEASE_MANIFEST.md`; hashes: `research/V1_RELEASE_CHECKSUMS.txt`.

## 2. Private release status
- Remote `origin` = https://github.com/YuvrajSinghBhadoria2/mosaic.git —
  verified **PRIVATE** and **empty** (`git ls-remote origin` empty).
- **No push has been performed.** Push awaits explicit user authorization;
  exact commands in `research/PRIVATE_RELEASE_READINESS.md` §Execute.
- No public repository created; nothing published.

## 3. V1.1 branch
- Branch `research/v1.1-improvements` from tag mosaic-v1.0 (commits 587a30b,
  545e45b). V1.0 paper/evidence untouched (diff vs tag empty for PAPER_DRAFT.md
  and all raw exp_* artifacts; auditor-verified).

## 4. New experiments completed in v1.1
Exp D subset (adaptive<SSD all cells), B secondary traces (both), selective
quantization (all FAIL C7), C8 model-v2 refit (rejected — worse), C9 oracle
analysis (PASS vs lossless oracle 1.113x, labelled estimate), 1.7B
feasibility probe (identical first-8 tokens; ~7 tok/s end-to-end).

## 5. C7/C8 improvement results
- C7: selective INT8 (K-only 249/256, V-only 245/256, half-blocks 245/256)
  — none reaches 251/256. **C7 remains FAIL.**
- C8: per-block-term v2 worsens held-out MAPE (int8 29.5% vs 26.6%).
  **C8 remains FAIL.** Both documented in `research/V1_1_RESEARCH_IMPROVEMENTS.md`.

## 6. Outstanding criteria
C2 FAIL (stable-ample tax) · C7 FAIL · C8 FAIL · C9 PASS (lossless oracle) ·
C10 PASS · C4 PARTIAL (p95 unrecorded). 1.7B full subset, Exp D standalone
full protocol, and B traces beyond the three preregistered remain open.

## 7. New statistical results
C9 oracle ratios (1.113 lossless / 2.154 any-policy, labelled estimates);
C10 corrected-rerun ratios (0.753x N=2 tight, 0.689x N=4 tight);
per-budget Exp C ratios (2048@100% 0.705x n=3 anomaly flagged, not pooled).

## 8. Updated figures
fig08 (A/B/C), fig09 (concurrency) added; fig05 updated to G2 (L≤2048);
all with manifests + alt text; QA 14/14 PASS (auditor round 3 re-verified).

## 9. Paper changes
v1.0 paper frozen at tag. v1.1 draft = `research/PAPER_DRAFT_V1_1.md`
(v1.0 text + post-freeze addendum A–G). No claim strengthened without data.

## 10. Remaining limitations
n=5 primaries; single machine/model (1.7B probe only); macOS-only verified
(Linux untested); per-block-file SSD layout; Python harness overhead inside
tiered-decode timings; C9 oracle is an aggregate-based estimate.

## 11. Exact reproduction commands
`research/EXPERIMENT_REPRODUCTION.md` (build, sanitizers incl. TSan,
every experiment, figures, paper PDF).

## 12. Final research-readiness assessment
**RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED** (unchanged
from v1.0; v1.1 closed C9/C10 and strengthened the boundary map without
changing any FAIL verdict). Independent audit round 3: v1.1 claims
supported, frozen v1.0 intact, 7 PASS / 1 PARTIAL / 0 FAIL on corrections.
