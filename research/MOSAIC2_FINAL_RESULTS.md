# MOSAIC — Final Results (evidence-backed)

Date: 2026-12-17
Branch: `research/mosaic-software-factory` (HEAD at time of writing; see git log)
Scope: consolidated, honest results for the core MOSAIC contribution and the MOSAIC 2.0 frozen 8-criteria program. No new features; no threshold/protocol changes.

## 1) Core contribution (demonstrated)

MOSAIC is a CPU-native adaptive lossless KV-cache placement system for llama.cpp inference: it measures block pressure, selects RAM / compressed RAM (zlib) / SSD placement by predicted cost, and restores blocks byte-exactly so generation output remains token-identical.

Evidence:
- Real llama.cpp integration / custom Option-B HTTP server over patched libllama: `python/mosaic_server.py`, `python/llamacpp_backend.py`, demo artifacts `benchmarks/results/llama_server_test_20261215_124948.json`.
- Token-exact restoration / correctness gate: all recorded MOSAIC v1/v2 runs used exactness checks; 213/213 C++ tests pass (`./build/mosaic_tests`), fuzz smoke no-crash (`./build/fuzz_smoke 1 50000`).
- v1 lossless placement vs baselines (frozen): 135M 0.599×/0.592×/0.557× vs lossless SSD (macOS+Linux, CIs <0.90); 1.7B 0.931× (missed target) — see v1 paper/artifacts and `research/MOSAIC2_GAP_AUDIT.md`.
- Lossy compression negative (preserved): C7 argmax failures (INT8 242–244/256, FP16 whole 249/256, safe-8 248/256; gate 251/256). Not used.
- Concurrency/scheduler evidence: 8-session scheduler tests pass; 32-session proof 32/32 exact (`benchmarks/results/scheduler32_*.json`, `benchmarks/test_scheduler32.py`); 160-request soak 0 errors/mismatches, RSS growth 18.3MB, pins cleared (`benchmarks/results/soak_*.json`).

## 2) MOSAIC 2.0 eight-criteria results (frozen finish line)

| Criterion | Verdict | Key evidence | Notes / why not PASS |
|---|---|---|---|
| C1 32 concurrent sessions | PARTIAL | `scheduler32_*.json` (32/32 exact, 24.7s vs 94.5s baseline context); `soak_*.json` (160 mixed, 0 errors/leaks); `test_scheduler8.py`/`test_scheduler32.py`/`test_soak.py` | Missing one integrated 32-session reliability artifact under full pressure+predictor+SLO+real-PSI. |
| C2 Predictor beats reactive | **FAIL** (preregistered) | `benchmarks/results/mosaic2_confirmatory_20261217_144934.json`, `benchmarks/results/mosaic2_c2_confirmatory_verdict_20261217.json` (9 blocks, seed 20261217, frozen 822316b). 2016/2016 exact (G1 PASS). P1 median p95I ratio 0.916, 95% CI [0.691,1.160] (needs <=0.90 & CI upper <1.0) FAIL. G2 0.0pp PASS. G3 makespan 1.023 PASS. G4 batch p95 0.960 PASS. G5 SSD 1.481 (>1.25) FAIL. | Honest negative. No threshold/protocol change. |
| C3 Real Linux PSI controls memory decisions | PARTIAL | `mosaic2_psi_live_validation_20261217.json` (real `/proc/pressure/*` visible in Colima Linux guest). `mosaic2_c3_psi_linux_e2e_20261217.json` (linux-built libllama+libmosaic; server ran in Linux guest; PSI available=true; control+`--psi-budget` served requests, rc=0). | PSI read/plumbing proven; no convincing automatic PSI-driven budget/placement transition captured (pressure too short/weak to move avg60/avg10 materially in constrained VM). |
| C4 SLO protection | PARTIAL (no benefit shown) | `research/MOSAIC2_SLO_PROTOCOL.md` (pre-eval + addendum); `benchmarks/c4_slo_eval.py`; `benchmarks/results/mosaic2_c4_slo_eval_20261217.json`. Control I p95 1.48s / B 5.83s; treatment I p95 1.82s / B 6.56s; 0 SLO violations both; 0 errors. | Minimal admission-priority mechanism exists, but no >=10% interactive p95 improvement and no SLO violations prevented. |
| C5 Token-exact correctness | PASS (all recorded runs) | 32/32 scheduler; 160/160 soak; 4 pre-freeze pilots 112/112; confirmatory 2016/2016 exact; C3 requests served; 213/213 C++ tests; fuzz smoke no crash. | Must remain invariant. |
| C6 Long-running reliability | PARTIAL | 160-request soak (0 errors/mismatches, RSS growth 18.3MB, pins cleared) + repeat soak (0 errors/mismatches, RSS growth 10.3MB, 166.3s, `soak_test_20261217_194846.json`). 213/213 tests + fuzz smoke (Release). ASan+UBSan build: 213/213 tests pass, fuzz smoke no-crash (`build-asan/`). Clean shutdowns in pilots/confirmatory/C3. | No TSan run; no extended integrated long-run under combined pressure+SLO+PSI+predictor. |
| C7 Reproducible baselines | PARTIAL | v1 baselines frozen; MOSAIC2 trace/refs/pilots; C2 confirmatory raw+manifest+verdict committed. | C4/C3/integrated comparison package incomplete. |
| C8 Independent reproduction package | PARTIAL | v1 paper/code packages refreshed (`research/paper_rebuild/`); build/test commands known; raw results committed on branch. | No clean-checkout end-to-end 2.0 reproduction; Linux guest steps not fully packaged; paper not reconciled to C2 FAIL / C3,C4 partial. |

## 3) C2 detail (preserved negative)

Pre-freeze pilots (descriptive, not confirmatory): 4 configs (w_B 0.5, 0.75, 0.9, 0.75+glide0.5) all 112/112 exact; none showed P1 win / safe guardrails. Confirmatory (frozen, preregistered): 9 blocks, 2016/2016 exact, P1 FAIL (median 0.916, CI [0.691,1.160]), G5 FAIL (SSD 1.481x), G2/G3/G4 PASS. Negative result is final for this protocol.

## 4) C3 diagnosis (concrete)

- PSI signal is real and readable in Linux guest (`/proc/pressure/memory`, available=true).
- Server PSI coupling exists (`--psi-budget`) and uses `max(full_avg60/5, some_avg60/20)` (60s window). See `python/mosaic_server.py` `effective_budget_frac()`.
- Failed to demonstrate transition because test pressure was short/weak in constrained VM (avg10 stayed 0.0, avg60 moved only to ~0.06) — insufficient to cross coupling threshold. This is an environment/test-window issue, not evidence that PSI was fabricated.
- A valid retest would require sustained memory reclaim pressure producing measurable avg60/avg10 rise while server is serving; only then can budget/placement transition be observed. No code/threshold change performed.

## 5) Decision

- **MOSAIC 2.0 (all 8 criteria): NOT COMPLETE.** C2 FAIL; C3/C4/C1/C6/C7/C8 PARTIAL; C5 PASS so far.
- **Core MOSAIC contribution (CPU-native adaptive lossless KV placement for llama.cpp, token-exact, real integration, measured baseline evidence): READY TO FREEZE AS RESEARCH RELEASE CANDIDATE**, with explicit caveats that MOSAIC2 predictive/SLO/PSI-autonomous claims are not proven (C2 negative, C3/C4 partial). Release text must not claim 2.0 eight-criteria completion.
