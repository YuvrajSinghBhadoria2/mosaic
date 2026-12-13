# MOSAIC — Final Benchmark Report (index to raw evidence)

Raw data: benchmarks/results/ (138 CSV + 41 JSON at v1.0 freeze; ultimate
branch adds only). Frozen files byte-identical (orchestrator validate PASS).

| Exp | Question | Headline (stored) | Verdict |
|---|---|---|---|
| H v2 | shift adaptation | adaptive/SSD 0.804x median ratio, CI [0.646,0.952] | C1 PASS* |
| A/C2fix | ample overhead | v1.0 1.233x FAIL; v1.1 0.999x | C2 driver-dependent |
| C | block/budget ablation | bs sweep + budget sweep stored | PASS records |
| D | static matrix | adaptive < SSD all 6 subset cells | subset DONE |
| E | SSD patterns | single vs per-block, warm/direct/cold tiers | DONE |
| F | PPL quality | INT8 dPPL/argmax fail C7; hybrids <=249/256 | C7 FAIL |
| G2 | recompute crossover | no crossover L<=2048 (54-190x) | DONE |
| I | concurrency | 0.753x N=2 tight (corrected rerun) | C10 PASS |
| J | prediction | MAPE int8 26.6% | C8 FAIL |
| C9 | oracle gap | 1.11x lossless EST / 2.15x any EST | PASS/FAIL split |
| 17B-sub | cross-model | adaptive 83.7s < ssd 114.5s tight35%, n=1 | probe-ext. |

Caveats: static_ssd accounted peak is sampled post-move every step (~0 by
construction on the static path; not a budget-compliance measure); oracle values are labelled estimates; Exp I first
runs superseded (documented, retained). Stats: research/STATISTICAL_VALIDATION.md.
