# MOSAIC 2.0 — SLO Protection Evaluation Protocol (draft, pre-implementation)

Status: DRAFT (define before confirmatory SLO evaluation). No thresholds relaxed vs existing plan.

## Goal (C4)
Demonstrate that SLO-aware scheduling measurably protects latency-sensitive (interactive) requests over the existing non-SLO scheduler under identical workload and memory budget, without starving batch sessions and without breaking token-exact output.

## Existing baseline (control)
- Current server scheduler: FIFO admission, fixed fair-share byte caps (`total_ram_budget_bytes / max_sessions`), no priority-aware admission/reordering; predictor class weight exists but no scheduling priority. This is the control.

## Request classes / targets (predefined)
- Interactive (I): short prompts / 16-token gen; target SLO = p95 end-to-end latency <= 15.0 s under trace pressure profile (same as MOSAIC2 plan). SLO violation = latency > 15.0 s.
- Batch (B): long prompt / 32-token gen; target SLO = p95 <= 45.0 s (descriptive guardrail, not primary). Starvation guardrail: batch completion rate > 0 and batch p95 degradation <= 25% vs control (or absolute <= 45s) under same load.

## Metrics (all recorded)
TTFT proxy (first-token/start latency if available; else end-to-end), end-to-end latency per request, TPOT proxy (latency/max_tokens), p95/p99 per class, SLO violation rate per class, throughput (scored tokens/s), fairness (per-session median latency; worst/best within class), exactness count, demotions/SSD bytes.

## Workload / conditions
- Identical trace (MOSAIC2-TRACE-v1, 112 requests, 8 sessions, 14 turns, pressure phases W/A/B/C/D/E/F), identical model (SmolLM2-135M Q8_0), identical budget/pressure map, identical pool/threads/max_sessions.
- Control: `--no-slo-scheduling` (or current default without SLO priority) + same predictor/budget settings as treatment except SLO scheduling.
- Treatment: SLO-aware scheduling enabled (priority admission/reorder for interactive; batch never starved — bounded by fairness rule).

## Minimal implementation allowed (only if missing)
- Priority-aware ready-queue/admission: interactive requests may be served before queued batch requests when both waiting; no request dropped; batch starvation prevention (e.g. batch not delayed beyond 1 interactive completion or aging bound). No change to token generation, budgets, or exactness path.

## PASS criterion (predefined)
- C4 PASS only if: interactive SLO violation rate is lower in treatment than control by >= 10 percentage points OR interactive p95 improves by >= 10% (ratio <=0.90) with 95% bootstrap CI < 1.0 across >=5 paired episodes; AND batch starvation guardrail holds (no batch class p95 regression >25% and no zero-throughput batch window); AND 100% token-exact in both arms.
- If not met, record FAIL/PARTIAL honestly.

## Evidence artifacts
- protocol file (this), raw per-request JSON/JSONL, summary table, script/command, commit hash, machine config.
