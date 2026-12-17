# MOSAIC 2.0 gap audit — vision vs. current implementation

Date: 2026-12-17. Method: code/artifact inspection (grep + verified test
artifacts). MOSAIC v1 (paper, frozen evidence) is preserved; this audit only
identifies what a next version must add. Nothing here changes v1 claims.

## Capability audit

| Vision capability | Status | Evidence in current code/artifacts | Gap to build |
|---|---|---|---|
| Reactive measured-cost placement (RAM/compressed/SSD/dropped) | DONE (v1) | `include/mosaic/block_manager.hpp` tiers + `ram_budget_bytes`, `over_budget()`; EMA cost model (paper Sec. 3.2) | — |
| Byte-exact demote/restore (token-exact outputs) | DONE (v1) | llama.cpp accessor patch (copy-out/in); verified sequential + concurrent-vs-vanilla (upstream test artifact) | — |
| Real serving (not simulation) | DONE (v1) | Option-B HTTP server over patched libllama; Option-A hooks in upstream `llama-server` (paper Sec. 6.6) | — |
| Multi-session concurrency | PARTIAL | Backend pool with per-session checkout (`python/mosaic_server.py:169-175`, `--pool` configurable); verified at pool=2 (concurrent 6.83 s vs 9.17 s sequential, both token-exact; artifact `llama_server_test_20261215_124948.json`) | Scheduler: per-session budgets, fairness, admission control; prove 8/16 sessions |
| External memory pressure response | PARTIAL | Squeezer-driven live demo (0/728/1542 demotions at 0/35/70%, token-exact; Appendix B) | OS-native pressure sensing (below) |
| Predictive KV management | MISSING | No forecast/reuse predictor in `include/`, `src/`, `python/` (grep: no hits) | Predictor: block reuse + upcoming demand from session history |
| OS-level integration (Linux PSI) | MISSING | No `/proc/pressure` reading anywhere (grep: no hits); pressure is synthetic (squeezer) or accounted-budget only | PSI sensor (`/proc/pressure/memory`) feeding the controller |
| SLO-aware scheduling | MISSING | No SLO/latency-target/deadline concepts in code (grep: no hits) | Request classes (interactive/batch) + SLO-violation objective in placement |
| Heterogeneous memory (remote/NVMe/RDMA) | MISSING | Local POSIX SSD only; no remote/NVMe code (grep: no hits) | Defer — only after predictive multi-tenant core is proven |

## Stop-criteria checklist (vision vs. today)

- Real LLM serving, not simulation — DONE
- Multiple concurrent sessions — PARTIAL (2 proven; 8+ not yet)
- Autonomous predictive decisions — NOT YET (controller is reactive EMA)
- Real memory pressure — PARTIAL (external squeezer yes; OS PSI no)
- Token-exact restoration — DONE
- Beats reactive controller on predefined workloads — NOT YET TESTED (needs predictor first; falsifiable comparison, negative result publishable)
- Reproducible vs strong baselines — PARTIAL (static lossless baselines done; predictive-vs-reactive comparison is the 2.0 experiment)

## Recommended build order (gaps only, in value/effort order)

1. Multi-session scheduler on the existing pool: per-session RAM budgets,
   fairness/admission, prove 8 sessions token-exact (135M first).
   Exit: 8 concurrent sessions, correct isolated KV state.
2. Linux PSI sensor (`/proc/pressure/memory`) as real telemetry feeding
   budget adaptation (predictor connects to this telemetry next step,
   not built standalone).
   Exit: real OS pressure automatically influences placement.
3. Predictor: reuse-distance + demand history + PSI telemetry (simple,
   deterministic first; no ML hype), evaluated on prediction error and
   decision improvement vs the reactive controller.
   Exit: predictions measurably improve decisions (preregistered metric).
4. SLO classes: latency-target weights in the placement objective;
   success metric = SLO violations + p95 latency vs reactive controller
   under an identical dynamic-pressure workload trace (preregister).
   Exit: important requests receive measurable latency protection.
5. Heterogeneous/remote memory: optional research extension, only after
   1–4 are proven.

## Completion rule

A feature is not complete because the code works. It is complete only when
its correctness (token-exactness asserted on every run), performance
improvement (predefined metric vs the previous controller/baseline), and
reproducibility (script + raw artifact committed) are all demonstrated.
Every step above must pass its exit condition before the next step starts.

## MOSAIC 2.0 finish line (declared 2026-12-17 — scope frozen)

MOSAIC 2.0 is complete when ALL of the following are demonstrated:

1. 32 concurrent sessions work reliably (staged: 8 → 16 → 32, short contexts
   first; 32K-context proof is single-session unless RAM allows more).
2. Predictive control demonstrably improves on reactive control
   (preregistered metric, identical workload trace).
3. Real Linux pressure (PSI) drives autonomous placement decisions.
4. SLO-aware scheduling measurably protects latency-sensitive requests.
5. Outputs remain token-exact in every run.
6. No cross-session corruption, leaks, or unresolved critical failures
   (long-running soak test).
7. Results reproducible against agreed baselines (static lossless +
   reactive controller), scripts + raw artifacts committed.
8. Final paper/code/benchmarks independently reproducible from the repo.

Milestones: (1) scheduler 8→32 sessions, (2) PSI telemetry, (3) predictor
on PSI+reuse history, (4) SLO classes, (5) autonomous end-to-end validation
(arrivals/cancellations/pressure steps), (6) scale ladder within hardware
limits (135M many sessions; 1.7B fewer sessions; 32K single-session;
7B only if a suitable machine appears — not required for completion).
Remote memory stays optional/out of the finish line.

Planning estimate (not a promise): 9–15 focused weeks total
(scheduler 2–3, PSI 1–2, predictor 2–3, SLO 2–3, integrated evaluation
+ paper 2–4), i.e. roughly 2–4 months including failed experiments.
Hardware reality check: the current 16 GB laptop bounds simultaneous
sessions × context; the session ladder therefore pairs session count with
short contexts, and long-context proof is single-session.

Scope freeze: new feature ideas go to a MOSAIC 3.0 list, never into 2.0.
When criteria 1–8 above all pass, development stops and 2.0 is declared
complete (paper submitted to the next venue window).

Explicitly NOT to rebuild: dashboard, compression codecs/selectivity
(closed negative result), storage tiers, HTTP server shell, 7B-for-scale.

## C2 confirmatory result (2026-12-17, frozen protocol)

- Protocol: `research/MOSAIC2_EXPERIMENT_PLAN.md` (frozen commit 822316b; §6 thresholds unchanged).
- Manifest: `benchmarks/results/mosaic2_confirmatory_20261217_144934.json` (9 blocks, seed=20261217, randomized order, 3-min cooldowns).
- Verdict artifact: `benchmarks/results/mosaic2_c2_confirmatory_verdict_20261217.json`.
- Exactness: 2016/2016 requests token-exact (112/112 both arms, all 9 blocks) — G1 PASS.
- Primary P1 (p95I ratio Predictive/Reactive): median 0.916, 95% bootstrap CI [0.691, 1.160] (needs <=0.90 AND CI upper < 1.00) — **FAIL**.
- G2 SLO-I diff median 0.0pp (<= +5pp) — PASS. G3 makespan median 1.023 (<=1.05) — PASS. G4 batch p95 median 0.960 (<=1.10) — PASS. G5 SSD written/read median 1.481 (<=1.25) — **FAIL**.
- **Overall C2: FAIL (honest, preregistered).** Negative result preserved; no threshold/protocol changes.
