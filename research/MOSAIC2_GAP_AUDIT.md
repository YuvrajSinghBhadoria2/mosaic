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

Explicitly NOT to rebuild: dashboard, compression codecs/selectivity
(closed negative result), storage tiers, HTTP server shell, 7B-for-scale.
