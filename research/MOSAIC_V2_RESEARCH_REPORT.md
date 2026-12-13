# MOSAIC V2 — Research Report (delta over FINAL_RESEARCH_REPORT.md)

New evidence (all labelled, stored):
- Real llama.cpp integration: MOSAIC tiers + real controller operate on a
  production CPU inference runtime; lossless arms token-identical (24/24)
  across 3 model configs; controller demoted 623/990 (135M) and 498/792
  (1.7B) blocks under 35% budget, restore exact.
- Multi-model feasibility: 1.7B Q8/Q4 managed runs complete <25s at demo scale.
- Linux CI: build + 136 tests + validate PASS (run 49085764671) after 4
  portability fixes — first non-macOS execution evidence (tests only).
Unchanged: C7 FAIL, C8 FAIL (historical, visible); C1/C2/C4/C9/C10 as v1.1.
New limitations: llama demo eviction is simulated (zeroing) — per-block
eviction does not exist in llama public API; recompute-on-llama undemonstrated;
n=1 cross-model; Linux benchmarks untested; ARM blocked.
Verdict unchanged: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.
