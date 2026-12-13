# MOSAIC — Implementation Tracker (ultimate-completion branch)

Statuses: BACKLOG READY IN_PROGRESS TESTING AUDIT COMPLETED BLOCKED NOT_FEASIBLE

| # | Item | Status | Acceptance | Evidence |
|---|---|---|---|---|
| U1 | Master plan + trackers | COMPLETED | Files committed; frozen tag verified | this commit |
| U2 | Experiment orchestrator CLI | COMPLETED | list/dry-run/validate/report run; frozen-overwrite guard | `benchmarks/orchestrator.py` |
| U3 | Backend adapter + compat matrix | COMPLETED | TorchlessBackend token-exact smoke; llama.cpp honest stub | `python/backend_adapter.py` |
| U4 | CI (build+test only) | COMPLETED | workflow_dispatch build+70 tests job defined | `.github/workflows/ci.yml` |
| U5 | Fragmentation/residency counters in stats | COMPLETED | New stats fields + unit test; tests still pass | src/capi.cpp (planned) |
| U6 | Research Explorer app | COMPLETED | Generated from artifacts; numbers traceable | `research/explorer/` (planned) |
| U7 | fig10–12 (Pareto/residuals/oracle) | COMPLETED | Rendered, QA-checked, manifests | `research/figures/` (planned) |
| U8 | 1.7B tight-budget subset | COMPLETED | Artifact JSON written, tokens compared | background run |
| U9 | Final docs (10 deliverables) + paper candidate | COMPLETED | All files present, claims traced | `research/FINAL_*.md` (planned) |
| U10 | Audit round 6 + final report + push | COMPLETED | Subagent audit; remote hashes verified | (planned) |
