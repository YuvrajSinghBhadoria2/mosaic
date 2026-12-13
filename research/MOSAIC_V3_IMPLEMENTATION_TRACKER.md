# MOSAIC V3 — Implementation Tracker
| Item | Status | Evidence |
|---|---|---|
| A baseline reproduce | COMPLETED | MOSAIC_V3_BASELINE.md |
| B Linux runtime reclaim | IN_PROGRESS | CI runs 49091377712(fail,libnames), 49091760896(fail,pos-bug), rerun pending |
| C multi-request | COMPLETED | exp_multiseq (both seqs exact, isolation true) |
| D policy comparison | COMPLETED | exp_policies (trace replay + live LRU) |
| E SSD single-file | BACKLOG | Exp E comparative data exists; implementation deferred w/ rationale |
| F n=10 reps 135M | IN_PROGRESS | reps script |
| G C8 bias hypothesis | COMPLETED_NEGATIVE | analysis_c8_bias_exploratory.json |
| H page faults in exp | COMPLETED | mem_kb minflt/majflt (both platforms) |
| I sanitizers rerun | BACKLOG | — |
| J explorer/fig15 | BACKLOG | — |
| K audit round 10 | BACKLOG | — |
| L paper/final | BACKLOG | — |
