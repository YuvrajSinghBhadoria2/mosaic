# MOSAIC — Ultimate Completion Master Plan

Date: 2026-12-13. Branch: `research/ultimate-completion` (from verified
`research/v1.1-improvements` @ `4813eed`). Frozen baseline `mosaic-v1.0` =
`144094beb72e4b574829a01dfb143e0a4b8b8671` — never moved/modified.
Remote: `YuvrajSinghBhadoria2/mosaic`, verified `PRIVATE` (gh API), in sync
at plan time (`main=1406f9a` PR#1 merge, `research/v1.1-improvements=4813eed`).

## 1. Existing capabilities (verified, do not rebuild)

- C++17 `libmosaic`: BlockManager (RAM/compressed/SSD/dropped tiers,
  accounted-KV hard budget), Raw/Zlib/FP16/INT8 codecs, EMA CostModel,
  AdaptiveController v2 (single-pass ranking, hysteresis), PressureMonitor,
  HwInfo, C ABI. 70/70 tests incl. C4 checks; ASan/UBSan/TSan clean in v1.1.
- Backend: Torchless vendored (`vendor/torchless/`) with additive KV-accessor
  patch only; Python driver (`python/mosaic_driver.py`) token-exact switch
  round-trips; oracle parity 12/12 on SmolLM2-135M Q8_0.
- Experiments A–J (+G2, H2 traces, selective v1/v2, C8 v2/v3, C2 fix, C4 probe,
  1.7B probe) with raw CSV/JSON preserved in `benchmarks/results/`.
- Criteria (v1.1): C1 PASS, C2 PASS (v1.1 driver 0.999x; v1.0 FAIL preserved),
  C3 PASS, C4 PASS (p95 instrumented), C5 PASS, C6 PASS, C7 FAIL, C8 FAIL,
  C9 PASS vs lossless oracle, C10 PASS.
- Figures fig00–fig09 + arch diagrams in Geometric Silence style
  (SVG/PDF/PNG + manifests + QA). Paper draft (frozen) + v1.1 addendum.
- Independent audits rounds 1–5 appended in `research/*AUDIT*.md`.

## 2. Missing capabilities / gaps addressed by this mission

| Gap | Work item | Feasibility |
|---|---|---|
| No experiment orchestrator (ad-hoc scripts) | `benchmarks/orchestrator.py` CLI: list/dry-run/run/resume/validate/report, machine+model metadata, checksums, never overwrites frozen artifacts | HIGH — pure Python around existing scripts |
| Backend claim broader than evidence | `python/backend_adapter.py` (Torchless impl + honest llama.cpp stub) + `research/FINAL_BACKEND_COMPATIBILITY.md` matrix | HIGH |
| No interactive explorer | `research/explorer/` generated from real result JSONs (evidence-linked, no hardcoded numbers) | HIGH |
| Missing Pareto/residual/oracle figures | fig10 Pareto, fig11 calibration residuals, fig12 oracle+overhead via existing `mosaicfig` kit | HIGH — stored data only |
| 1.7B cross-model evidence thin (probe only) | Bounded tight-budget 1.7B subset (adaptive vs static_ssd vs ram ref, n=1 labelled) | MEDIUM — ~5 min/arm class; run once |
| No CI | `.github/workflows/ci.yml` build+test only, `workflow_dispatch` + push on branch (no benchmarks) | HIGH |
| Fragmentation not exposed | Expose per-tier residency/fragmentation counters in stats JSON + unit test | MEDIUM — small C++ change, rebuild+test |
| Docs fragmented/stale TODO | Final deliverable docs (10), consolidated paper candidate, updated README/docs/trackers | HIGH |
| Final independent check missing for ultimate branch | Audit round 6 via subagent | HIGH |

## 3. Technical debt (carried, tracked in `research/TECHNICAL_DEBT.md`)

- SSD tier: file-per-block + per-file fsync dominates place cost (C4 note);
  single-file layout measured in Exp E but not adopted in manager.
- macOS-only verified; Linux/io_uring backend NOT FEASIBLE to verify here.
- n=5 primaries; single machine/model for preregistered cells.
- `recompute_tokens` manager stat counts callback requests (driver counter
  is ground truth) — documented, not redefined in frozen artifacts.

## 4. Research gaps classified

- C7 INT8 transparency: FAIL after selective v1+v2 — closed negative result.
- C8 prediction: v1 stands; v2/v3 rejected — closed negative result.
- Exp D full protocol (incl. recompute arm at all cells): recompute arm
  infeasible at measured scales (54–190x cost); subset done, remainder
  classified NOT_FEASIBLE with crossover evidence.
- Cross-architecture (ARM/AVX-512) validation: BLOCKED (single machine).

## 5. Engineering risks

- Any C++ change risks driver ABI drift → full rebuild + 70 tests + oracle
  spot-check before commit; frozen tag/results untouched (diff-checked).
- Long benchmark runs: bounded, sequential, disk-checked (49 GiB free).
- Explorer/figures must read stored artifacts only (assert-on-load kit).

## 6. Milestones & acceptance criteria

- M1 Plan/trackers committed. PASS = files exist, frozen tag verified.
- M2 Orchestrator + adapter + CI committed/verified (dry-run + validate run).
- M3 1.7B subset artifact + fig10–12 rendered/inspected/QA PASS.
- M4 Explorer builds from data; every displayed number traces to artifact.
- M5 Docs: 10 final deliverables + paper candidate; README updated.
- M6 C++ fragmentation counters + tests (≥70 PASS, fresh build).
- M7 Audit round 6 PASS-ish (no FAIL on new claims); final report;
  pushed, remote hashes verified, repo still PRIVATE.
