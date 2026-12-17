# MOSAIC 2.0 — Phase 0 Remaining-Work Register

Date: 2026-12-17 (Phase 0 audit)
Auditor: execution agent (code/artifact/git inspection)
Source of truth: `research/MOSAIC2_GAP_AUDIT.md` (commit a25a231) + artifacts on `research/mosaic-software-factory`.

## Git / execution state
- Branch: `research/mosaic-software-factory` (pushed, ahead of `origin/main`; no merge, no main push).
- Freeze commit (protocol): `822316b` (MOSAIC2: freeze protocol for confirmatory w_B=0.75, full glide).
- Latest commit: `725c562` (PSI live signal validation artifact).
- Dirty/untracked (non-conflicting): old audit-manifest jsons, `mosaic2_confirmatory_20261217_144934.json` (in-progress), pilot result files from running confirmatory, paper build logs. No source-code edits in flight.
- `mosaic-v1.0` tag preserved (not touched).

## Running experiment (do not disturb)
- Preregistered 9-block confirmatory predictive-vs-reactive is RUNNING (pid observed, block 2/9 in progress at audit time).
- Runner: `/tmp/mosaic2_confirmatory.py` (seed=20261217, randomized arm order, 3-min cooldown, 9 blocks x 2 arms). Log: `/tmp/mosaic2_confirmatory.log`. Manifest: `benchmarks/results/mosaic2_confirmatory_20261217_144934.json`.
- Protocol frozen per `research/MOSAIC2_EXPERIMENT_PLAN.md` (§6 thresholds unchanged). No protocol/code changes allowed while running.

## Criterion status (honest)

| Criterion | Status | Evidence (existing) | Remaining gap / blocker | Next action |
|---|---|---|---|---|
| C1 32 concurrent sessions | PARTIAL | 32/32 token-exact (`benchmarks/results/scheduler32_*.json`, `benchmarks/test_scheduler32.py`); 160-request soak 0 errors/leaks (`benchmarks/results/soak_*.json`, `benchmarks/test_soak.py`); scheduler8/cancel/sticky tests pass | Full integrated pressure+predictor+SLO reliability at agreed 32-session protocol not yet closed; need explicit integrated C1 protocol artifact | After confirmatory ends, run integrated 32-session reliability under pressure+SLO+predictor config; commit artifact |
| C2 Predictive beats reactive | PARTIAL/AT RISK | 4 pre-freeze pilots, all 112/112 exact, no P1 win (best p95I 1.009x; G3/G4/G5 over margins): `mosaic2_pilot_predictive_*` + reactive baseline `mosaic2_pilot_reactive_20261217_130620.json`; preregistered confirmatory RUNNING | Confirmatory not finished; pilot signal suggests likely FAIL on P1/G3/G5. Cannot claim PASS | Let confirmatory finish; collect manifest+raw; apply preregistered decision rule exactly; record PASS/FAIL honestly |
| C3 Real Linux PSI drives decisions | PARTIAL | PSI parser/CAPI/`/metrics`/`--psi-budget` in code; mac no-op safe; 213/213 C++ tests pass. Linux PSI signal live in Colima guest (`benchmarks/results/mosaic2_psi_live_validation_20261217.json`, `/proc/pressure/*` present) | No end-to-end server+squeezer+PSI-driven budget adjustment in Linux guest. libllama/model are macOS-local; Linux-built runtime/model availability in guest unverified | Verify/build Linux runtime+model in Colima; run server+squeezer in guest; show PSI changes budget and causes placement decisions; control run without PSI; commit artifact |
| C4 SLO protection | PARTIAL (code only) | SLO class field exists (`interactive`/`batch`) in server/trace; predictor uses class weight | No SLO-protection proof artifact; no TTFT/TPOT/p95/p99/SLO-violation/fairness comparison vs non-SLO scheduler under identical workload/budget; no defined SLO hypothesis before confirmatory eval | Define SLO eval protocol (before implementation changes); implement minimal missing SLO-aware scheduling only if needed; run controlled comparison; commit artifact |
| C5 Token-exact correctness | PASS (so far) | All recorded v1/v2 runs token-exact incl. 32-session, soak, 4 pilots, confirmatory episodes completed so far | Must hold for all remaining integrated tests | Keep exactness gate in every run; any mismatch = investigate/fail |
| C6 Long-running reliability | PARTIAL | 160-request soak 0 errors/mismatches, RSS growth 18.3MB, pins cleared (`soak_*.json`); clean shutdowns in pilots | Full integrated long-run under pressure+predictor+SLO not complete; no ASan/UBSan/TSan run recorded in this pass | Run integrated long-run; run available sanitizers/tests; monitor RSS/fds/native ctx/worker cleanup; commit logs |
| C7 Reproducible baseline comparisons | PARTIAL | Trace/refs/baseline pilot artifacts committed; confirmatory in progress | Confirmatory/baseline matrix incomplete; no final comparison report with CIs/config hashes | After confirmatory, produce comparison report from raw artifacts; include reactive+static lossless baselines; preserve negative results |
| C8 Independent reproduction package | PARTIAL | v1 paper/code packages refreshed; MOSAIC2 code/artifacts on branch; build instructions exist | Final integrated 2.0 evidence package incomplete; no clean-checkout reproduction of 2.0 confirmatory/PSI/SLO; paper not updated to final 2.0 measurements | After evidence closes, audit clean checkout/build/run; package raw data/scripts/configs; ensure paper claims match evidence |

## Immediate constraints / blockers
- Confirmatory is running: do not touch server code/protocol.
- Colima is up but Linux-built libllama/model not verified inside guest (blocks full C3 end-to-end).
- ArXiv upload requires user account/action (external).
- Merge/push-main/tag/release require explicit authorization (external).
- 16 GB RAM laptop: no 32 sessions x 32K; follow ladder.

## Next action (single)
Wait for confirmatory completion, then collect/apply preregistered decision rule and record C2 verdict (PASS/FAIL) with artifact refs; in parallel prepare C3 Linux-guest runtime check (no server-code changes).
