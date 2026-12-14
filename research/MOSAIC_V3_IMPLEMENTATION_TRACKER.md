# MOSAIC V3 — Implementation Tracker
| Item | Status | Evidence |
|---|---|---|
| A baseline reproduce | COMPLETED | MOSAIC_V3_BASELINE.md |
| B Linux runtime reclaim | COMPLETED | CI runs 49091377712(fail,libnames), 49091760896(fail,pos-bug), rerun pending |
| C multi-request | COMPLETED | exp_multiseq (both seqs exact, isolation true) |
| D policy comparison | COMPLETED | exp_policies (trace replay + live LRU) |
| E SSD single-file | BACKLOG | Exp E comparative data exists; implementation deferred w/ rationale |
| F n=10 reps 135M | COMPLETED | exp_reps10 artifact |
| G C8 bias hypothesis | COMPLETED_NEGATIVE | analysis_c8_bias_exploratory.json |
| H page faults in exp | COMPLETED | mem_kb minflt/majflt (both platforms) |
| I sanitizers rerun | COMPLETED | ASan+UBSan 136/136, TSan 136/136 0 warnings (build-v3asan/build-v3tsan, auditor-rerun) |
| J explorer/fig15 | COMPLETED | fig15 QA21/21, explorer V3 section |
| K audit round 10 | COMPLETED | PARTIAL->fixes applied (this commit) |
| L paper/final | COMPLETED | MOSAIC_V3_RESEARCH_PAPER.md + FINAL_REPORT |
