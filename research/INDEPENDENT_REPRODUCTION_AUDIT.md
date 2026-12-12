# MOSAIC — Independent Reproduction Audit

**Auditor role:** independent reproduction auditor (subagent). No main-agent
assertion was trusted; every number below was recomputed by the auditor from
raw files in `benchmarks/results/` (read-only) or by fresh execution.
**Constraints honoured:** nothing under `benchmarks/results/`, `src/`,
`include/`, `python/`, `benchmarks/*.py`, `research/figures/final/` or any
other existing file was modified. The only build directory created was
`build_indep/`. No `exp_*.py` benchmark was run. This file is the sole
output file created.
**Interpreter note:** the default `python3` on PATH
(`/Users/apple/open-discovery/.ruffenv/bin/python3`, 3.13.7) has no pandas
(`ModuleNotFoundError`). Recomputation used `/usr/local/bin/python3` (3.13.7,
pandas 2.3.2, numpy 2.2.6). The bootstrap was additionally replicated with
the stdlib-only logic of `benchmarks/bootstrap_c1.py`
(`random.Random(20261212).randrange`, sorted percentile indices
`int(0.025*B)` / `int(0.975*B)-1`), which is what produced the stored CI.

Overall verdict is at the end (§7). Per-item verdicts use PASS / FAIL / PARTIAL.

---

## 1. Clean Release build and tests — PASS (1 warning)

Commands (fresh directory, auditor-run):

```
rm -rf build_indep
cmake -S . -B build_indep -DCMAKE_BUILD_TYPE=Release   # exit 0, AppleClang 21.0.0.21000101, ZLIB 1.2.12
cmake --build build_indep -j6                          # exit 0
./build_indep/mosaic_tests                             # exit 0
./build_indep/hw_probe                                 # exit 0
```

- Targets built including the vendored Torchless target
  (`torchless_lib` → `build_indep/libq8.dylib`), `libmosaic_core.a`,
  `libmosaic.dylib`, `hw_probe`, `mosaic_tests`.
- **Exactly 1 compiler warning:** `tests/test_main.cpp:170:33: warning:
  unused variable 'nlayers' [-Wunused-variable]`. No other warnings.
- `mosaic_tests`: **68 passed, 0 failed** (exit 0). This matches the paper's
  "68 checks" claim (`research/PAPER_DRAFT.md:336`).
- `hw_probe` (exit 0): Intel i7-9750H, 6 physical / 12 logical cores,
  RAM 17,179,869,184 B (16 GiB), AVX2/F16C/FMA true, AVX-512 false,
  `memcpy_gbps` 6.105 on this run, macOS Darwin kernel 25.6.0 x86_64;
  `pressure_ratio=0.5177`. Corroborates the §6 testbed description;
  `sw_vers` independently gives macOS 26.7.3, as claimed in the paper.

**Verdict: PASS.** Fresh build from clean state reproduces; test count is exact.

---

## 2. Recomputation from raw artifacts

### 2.1 Exp H v2 — primary C1 (`workload_shift_v2_20261212_170718.csv`, 35 rows, 7 policies × 5 repeats)

Per-policy medians of `makespan_excl_prefill_s` (auditor recomputed):

| Policy | Median (s) | Min | Max | n |
|---|---:|---:|---:|---:|
| adaptive | 3.333984 | 2.675777 | 3.929124 | 5 |
| ram_only | 1.514231 | 1.214862 | 1.910958 | 5 |
| static_fp16 | 1.489501 | 1.283774 | 1.963150 | 5 |
| static_int8 | 1.700464 | 1.421366 | 2.159594 | 5 |
| static_recompute | 37.863430 | 34.402740 | 51.156234 | 5 |
| static_ssd | 4.148555 | 3.719546 | 6.062948 | 5 |
| static_zlib | 6.251609 | 5.358497 | 9.891599 | 5 |

- Ratio-of-medians adaptive/static_ssd = 3.333984/4.148555 = **0.8036493685**
  (claimed 0.804 — **PASS**).
- Ratio-of-medians adaptive/static_int8 = **1.9606324366** (claimed 1.961 — **PASS**).
- Paired ratios adaptive/SSD by repeat 0–4:
  [0.645714, 0.951763, 0.692660, 0.775700, 0.719383]; median paired = 0.719383;
  all five < 1 (matches `bootstrap_c1.json` and STATISTICAL_VALIDATION).
- Token exactness: `match0=match1=32` in all 35 runs (1120/1120 tokens on each
  sequence) — the "64/64 × 70" claim reproduces.

**Bootstrap (paired-block, seed 20261212, B=10000, ratio-of-medians):**
auditor replication using the original script's `random.Random` logic gives
95% CI **[0.645714, 0.951763]** vs claimed [0.646, 0.952] — **PASS** (exact to
stored `bootstrap_c1.json`: [0.6457136163707416, 0.9517630279236027]).
Unpaired sensitivity CI recomputed **[0.549895, 0.951763]** vs claimed
[0.550, 0.952] — PASS. Adaptive/static_int8 paired CI recomputed
[1.754722, 2.179670] vs paper [1.755, 2.180] — PASS.
Caveat (already in the docs, auditor-confirmed): with n=5 the bootstrap
distribution is discrete and the CI upper endpoint is exactly the largest
paired ratio (0.951763); Wilcoxon two-sided p=0.0625 is the n=5 floor
(all five paired differences negative). The formal C1 criterion
(median ≤0.90 and CI upper <1.00) is met; evidentiary weight is moderate.
**H v2 / C1 arithmetic: PASS.**

### 2.2 Crossover (`crossover_20261212_171211.csv`, 5 rows, L=64…1024)

Auditor recomputed `replay_s_median / ssd_restore_s_median` =
**77.468, 73.534, 82.163, 93.258, 100.555** at L=64/128/256/512/1024.
Range **73.5–100.6×** (claimed "73–101×, no crossover" — **PASS** for this
artifact). Replay per token 0.009138–0.016863 s/token, superlinear in L;
SSD restore 0.275–0.391 GB/s. No crossover in range; the JSON verdict
("NO crossover in measured range") matches the CSV exactly.

**But see §5.3/§2.8:** the later G2 rerun gives different ratios
(54–190× vs SSD-warm). The paper's "73–101×" is the crossover artifact's
numbers, not G2's, despite §13 implying otherwise.

### 2.3 Exp F perplexity / C7 (`exp_f_ppl_20261212_175541.json`)

| Arm | PPL | Auditor ΔPPL vs RAM | Stored ΔPPL | Argmax vs RAM |
|---|---:|---:|---:|---:|
| ram | 645.034254 | — | 0.0 | 256/256 |
| int8 | 646.136418 | **+0.170869%** | +0.170869% | **242/256 = 94.53%** |
| fp16 | 648.383867 | +0.519292% | +0.519292% | 246/256 = 96.09% |
| zlib | 645.034254 | **0.0 exactly** | 0.0 | 256/256 |
| ssd | 645.034254 | **0.0 exactly** | 0.0 | 256/256 |

INT8 ΔPPL +0.171% ≤ +2% passes the PPL leg; argmax 242/256 = 94.5% < 98%
fails the transparency leg; zlib/SSD deltas are exactly 0.0 (bit-identical
PPL to RAM, as stored). **C7 FAIL verdict reproduces exactly. PASS (audit).**

### 2.4 Exp J held-out cost model / C8 (`exp_j_180745.json`, 19 held-out cells)

Auditor recomputed, per op, MAPE = mean(|pred−actual|/actual)×100 and
bias = mean((pred−actual)/actual)×100 directly from `heldout_cells`
(pred_s, actual_s), independent of the stored rel_err/bias fields:

| Op | n | MAPE recomputed | MAPE stored | Bias recomputed | Bias stored |
|---|---:|---:|---:|---:|---:|
| ssd | 5 | 18.473974% | 18.473974% | −18.473974% | −18.473974% |
| int8 | 5 | 26.604933% | 26.604933% | +22.747072% | +22.747072% |
| fp16 | 3 | 3.336571% | 3.336571% | +0.199161% | +0.199161% |
| zlib | 3 | 3.183191% | 3.183191% | +1.386001% | +1.386001% |
| recompute | 3 | 12.547653% | 12.547653% | −0.355958% | −0.355958% |

All match stored `metrics` to <1e-6. Cheapest-action agreement: stored 1.00
(3/3 L cells, pred argmin = actual argmin = int8) — verified against the
cell values. Predicted crossover null = measured none ≤2048 — consistent.
**C8 FAIL reproduces** (INT8 MAPE 26.6% > 20% decompress limit; SSD bias
−18.5% and INT8 bias +22.7% breach ±10%; SSD MAPE 18.5% itself passes ≤25%).
Wording nuance: the paper's "no op crosses the >30% line" is true at
op-MAPE level (max 26.6%) but false per-cell (INT8 block-48/96 cells have
65.3%/54.6% relative error, which the same paragraph acknowledges). **PASS
(arithmetic) / PARTIAL (wording).**

### 2.5 Exp A / C2, C3, C4, C5, C6 (`exp_A_20261212_191845.csv`, 90 rows)

Auditor recomputed medians of `wall_s` by policy × `budget_frac` (5 reps each):

| Budget | adaptive | ram_only | static_ssd | static_int8 | static_fp16 | static_zlib |
|---:|---:|---:|---:|---:|---:|---:|
| 100% | 12.761351 | 10.350138 | 32.478655 | 21.536656 | 24.619097 | 58.842093 |
| 50% | 17.384309 | 10.491252 | 30.922773 | 19.563781 | 24.021476 | 61.848938 |
| 25% | 21.803772 | 10.861243 | 30.317310 | 21.464045 | 27.451676 | 67.752054 |

- **C2:** adaptive ample / RAM ample = 12.761351/10.350138 = **1.232964**
  (claimed 1.233 — **PASS**; >1.05, so C2 FAIL is correct).
- **C3 @50%:** compliant statics (accounted_peak ≤ budget in all 5 runs, the
  definition in STATISTICAL_VALIDATION): fp16, int8, ssd (zlib non-compliant,
  peak 27,089,206 > 14,745,600). Best compliant = static_int8 19.563781;
  ratio = 17.384309/19.563781 = **0.888597** (claimed 0.889 — PASS).
- **C3 @25%:** only static_ssd is strictly compliant (int8 peak 7,526,400
  exceeds budget 7,372,800 by 153,600 B; fp16/zlib exceed grossly).
  Ratio = 21.803772/30.317310 = **0.719186** (claimed 0.719 — PASS).
  *Sensitivity note:* under the looser C5 definition (≤budget+1 block =
  +2,949,120 B), static_int8 @25% would count as compliant and the ratio
  would be 21.803772/21.464045 = 1.016× — still ≤1.10, so C3 PASS is robust,
  but the quoted 0.719 depends on the strict definition, which is stated.
- **C4 decision compute:** adaptive `decision_compute_s/wall_s` over all 15
  adaptive runs: median **5.740e-05 = 0.00574%**, max **2.139e-04 = 0.02139%**
  (claimed median 0.0057%, max 0.021% — PASS). Per-decision p95 is indeed
  not recorded: the CSV carries only the per-run sum and `decision_calls`
  (=10 for every adaptive run), so no per-decision distribution can be
  reconstructed. C4 PARTIAL is the correct status.
- **C5 (Exp A leg):** adaptive `accounted_peak` equals budget exactly in
  every run at each level (7,372,800 / 14,745,600 / 29,491,200 B; 5/5 runs
  each) — PASS as documented.
- **C6 (Exp A leg):** `logit_maxdiff` = 0.0 for adaptive/ram_only/static_ssd/
  static_zlib in all 15 runs each; `argmax_match` = 128/128 for those four;
  static_int8 logit diff 19.287052 and argmax 6/128, static_fp16 26.752350
  and 31/128 in every run — exactly as the paper §8 states. PASS.

### 2.6 Exp I rerun2 (`exp_i_20261212_224405.csv`, 75 rows; `.json` per-cell medians)

All 15 stored `per_cell` medians in the JSON match auditor recomputation
from the CSV to <1e-9 (n=5 per cell). Headline cell:

- **N2_b0.5: adaptive median 5.646914 s vs static_ssd 7.503859 s, ratio
  0.752535** — matches the JSON exactly.
- N2_b1.0: adaptive 3.101949 vs ram_only 3.173126 (ratio 0.978) vs
  static_ssd 7.340973 (ratio 0.423).

**C10 re-evaluation (see §3):** the rerun2 data exist and satisfy the
preregistered C10 wording (2 contexts, tight/shared budget: adaptive ≤1.00×
best static, C5 holds): @50% ratio 0.753 ≤1.00 vs the only static run at
that budget (SSD); peaks: adaptive @50% = 26,542,080 B = exactly 50% of the
combined required 53,084,160 B, @100% = 52,715,520 B ≤ budget. The
documentation still says BLOCKED — a currency mismatch, detailed in §3/§5.

### 2.7 Model hash

Auditor `shasum -a 256 ~/open-discovery/torchless/models/smollm2-135m-q8_0.gguf`
= **`5a1395716f7913741cc51d98581b9b1228d80987a9f7d3664106742eb06bba83`**,
identical to the `model_sha256` stored in
`workload_shift_v2_20261212_170718.json` (and the other H/pilot JSONs) and to
the truncated hash in `PAPER_DRAFT.md:138`. **PASS.**

### 2.8 Additional recomputations performed for the paper spot-check (§5)

- **Exp B** (`exp_B_20261212_183432.csv`): median walls ram 11.272917,
  adaptive 13.485208, ssd 26.379677, int8 21.853204, zlib 58.066365;
  adaptive phase medians 8.871068 / 4.614141; `time_to_replan_tokens`
  adaptive [0,0,0,0,0]; lossless logit diffs 0.0, argmax 128/128 — all as
  claimed. B-series C5: using the budget function in `benchmarks/exp_abc.py:178-179`
  (req = 640×46080 = 29,491,200 B; 100% before gen-token 64, 25% = 7,372,800 B
  after; 1 block = 2,949,120 B), the auditor finds **0 of 3200 adaptive
  samples (640/rep × 5) above budget, above budget+1 block, or above
  budget+2 blocks**. The claim is true, but it is **not** in
  `analysis_c23456.json` (its `c5_check` returns None; the B section holds
  only C6/replan) — the docs' provenance for this number is wrong.
- **Exp C pooled vs per-budget:** pooled (both budgets, the
  `analysis_c23456.json` definition) adaptive/RAM medians reproduce exactly:
  128+64: 2.527918/2.449507 = 1.032; 512+128: 12.861309/10.184287 = 1.263;
  2048+128: 122.681757/95.031268 = 1.291. **Per-budget**, however:
  2048 @100% adaptive/RAM = 67.302352/95.425145 = **0.705** (adaptive
  *faster*, walls 59.7–103.0 s vs RAM 92.1–98.2 s), and @50% = 1.592.
  The pooled "context-growing tax 1.03→1.26→1.29×" narrative in the paper
  §8 and STATISTICAL_VALIDATION §C2 is therefore an artefact of pooling
  budgets without disclosure; the @100% 2048 cell contradicts it.
- **H2-low** (`exp_h2_low_20261212_210049.json`): adaptive 12.567331,
  ssd 16.627483 (ratio 0.756), int8 8.764017, ram 7.335145, all_match true —
  matches paper §7. **H2-shift** (`exp_h2_shift_20261212_212109.json`,
  completed 21:21, *before* the paper's mtime): adaptive 12.423795,
  ssd 18.587139 (ratio **0.668**), int8 12.407054 (ratio **1.001**),
  ram 11.722773, all_match true. The paper (§7) still calls this "pending".
- **G2 rerun** (`exp_g2_20261212_213540.csv`, 42 rows): recompute/SSD-warm =
  **54.23, 72.16, 91.16, 109.83, 105.57, 189.98** at L=64…2048;
  recompute/SSD-direct = 65.05…163.52; replay 10.48–29.95 ms/token;
  SSD-warm 0.235–0.349 GB/s; L=1024 restore order int8 0.0427 < fp16 0.0799
  < ssd_warm 0.1886 < zlib_ram 0.3764 << recompute 19.9155 s. Lossless
  (ssd_warm/direct/ssd_zlib/zlib_ram) logit diffs are 0.0 at all L including
  2048; recompute rows carry logit sentinel −1 (not measured) with
  kv_maxdiff_vs_snapshot 0.077–0.544 and argmax_match True; int8/fp16 argmax
  False at L=128 only. The paper §9 numbers (77/74/82/93/101×; 0.032/0.054/
  0.172/0.246/17.3 s) are the *crossover* artifact's values, not G2's.
- **Exp E** (`exp_e_20261212_180830.csv`): warm/single effective throughput
  medians 3915 MB/s @16 tok-equiv, 3049 @64, 1888 @256 — the paper's
  "~3.9 GB/s falling to ~1.9 GB/s" reproduces. PASS (approx. claim).
- **Ablations** (`ablations_20261212_171733.csv`): block-size adaptive
  medians 1.684 (8 tok) → 1.273 (16) → 1.079 (32) → 0.882 (64) — monotonic
  for adaptive and for static_ssd (2.523→1.294), but **not** for
  static_int8 (0.872, 0.951, 1.109, 0.799). Budget-sweep adaptive medians
  1.479 @15% → 1.316 @30% → 1.077 @60% → 0.840 @100% — monotonic, matches.
- **H place overhead:** v1 switch_place_s medians adaptive 2.439 s vs
  static_ssd 1.734 s (paper: 2.44 vs 1.73 — PASS); v2 adaptive place share
  median-of-ratios 34.7% of makespan (paper C4 discussion — PASS).

---

## 3. Criterion-by-criterion verdicts (C1–C10)

Documented status = `research/STATISTICAL_VALIDATION.md` +
`research/EXPERIMENT_COMPLETION_MATRIX.md` (they agree with each other and
with the paper header, §14 excepted below). Auditor verdict = recomputation.

| Crit | Documented | Auditor recomputation | Match? |
|---|---|---|---|
| C1 | **PASS** (formal, n=5 caveat) | Ratio 0.803649 ≤0.90; paired CI [0.645714, 0.951763] upper <1.00; Wilcoxon floor p=0.0625 two-sided. Formal PASS, weak-n caveat stands. | **PASS — matches** |
| C2 | **FAIL** | 1.232964 > 1.05. | **PASS — matches** |
| C3 | **PASS** | 0.888597 @50%, 0.719186 @25% under strict compliance; still PASS (1.016) under +1-block compliance @25%. | **PASS — matches** (definition-sensitive margin, §2.5) |
| C4 | **PARTIAL** | Compute leg passes (median 0.00574%, max 0.02139% ≤2%); per-decision p95 truly unrecorded (sum+count only); H v2 place share 34.7% is data movement, correctly excluded from the compute leg but means literal "controller wall ≤2%" is not claimed. | **PASS — matches** |
| C5 | **PASS** (A/B/H; "I-cell pending") | A peaks == budgets exactly (verified). B series 0.0% over budget/+1/+2 blocks over 3200 samples (auditor-computed, §2.8) — true, but absent from `analysis_c23456.json`, contrary to implied provenance. I rerun2 peaks ≤ budget (verified §2.6) — the "pending" caveat is now stale. | **PARTIAL** — verdict right, provenance/currency wrong |
| C6 | **PASS** (lossless) | A/B logit 0.0 + argmax 128/128 for adaptive/SSD/zlib; H 64/64 all policies; G2 SSD/zlib logit 0.0 at all L≤2048. Nuance: G2 recompute logit is a −1 sentinel (unmeasured) with KV diffs 0.077–0.544 — lossless *logit* equivalence for recompute itself is evidenced by token-exactness in H, not by a G2 logit measurement. | **PASS with nuance** |
| C7 | **FAIL** | ΔPPL +0.171% pass; argmax 242/256 = 94.5% <98% fail. FP16 also fails argmax (96.1%). | **PASS — matches** |
| C8 | **FAIL** | MAPE/bias table §2.4 exact; INT8 MAPE + both biases breach; agreement 1.00 passes; no crossover predicted or measured.">30% per-cell wording nuance (§2.4). | **PASS — matches** |
| C9 | **NOT TESTED** | No oracle artifact exists (no `*oracle*` file in results; both docs agree it was never constructed). Auditor cannot test it from stored data without constructing a new analysis, which is out of scope. | **PASS — matches (untestable as documented)** |
| C10 | **BLOCKED** ("Exp I crash; rerun pending") | Rerun2 (`exp_i_20261212_224405.{csv,json}`) is complete: N2 @50% ratio 0.752535 vs SSD, @100% 0.978 vs RAM-best, peaks ≤ budget — i.e. the preregistered C10 legs pass on the stored data (subject to the formal "best static" pool: at @50% only SSD was run). Docs (STATISTICS 21:03, MATRIX 22:10) predate the 22:44 rerun, but PAPER_DRAFT.md mtime is 22:53 — *after* the rerun — and still says BLOCKED in five places. | **FAIL — stale documentation mismatch** |

Net: **C1–C3, C7, C8 statuses and all their headline numbers reproduce
exactly. C4 PARTIAL is correct. C5/C6 PASS verdicts are supported but their
documented provenance is inaccurate in part. C10 BLOCKED is no longer true
of the artifacts; the stored rerun2 data support PASS, unrecorded as such
anywhere.**

---

## 4. Figures — manifests, hashes, exports

Auditor hashed every `sources[].sha256` (and byte counts) and every
`script_sha256` in all 14 manifests under `research/figures/manifests/`
against the working tree:

- **63/63 source entries exist and match their manifest SHA-256 and byte
  counts. 14/14 script hashes match. 0 failures.** This includes the data
  sources for fig02–fig08 (H v1/v2, decisions CSVs, Exp A/B/C/E/F/J,
  crossover, bootstrap, ablations, G2 rerun for fig05) and the code sources
  for fig01/arch_* (`src/block_manager.cpp`, `src/cost_model.cpp`,
  `src/capi.cpp`, `python/mosaic_driver.py`, `vendor/torchless/kernels/q8_gemv.c`,
  `mosaicfig/svg3.py`).
- **Exports:** all 10 `fig*` stems have pdf+svg+png in
  `research/figures/final/{pdf,svg,png}/` (fig05 and fig08 regenerated
  22:49–22:50 from G2/Exp A-B-C, consistent with their manifests).
  The 4 `arch_*` stems (arch_controller, arch_lifecycle, arch_pipeline,
  arch_system) have **no `exports` field in their manifests and no files in
  `final/`**; their pdf/svg/png exist instead under
  `research/figures/architecture/`. So "final pdf/svg/png exist for each
  stem" holds for 10/14 stems in `final/` and 14/14 stems somewhere.
  **Verdict: PARTIAL** (hash integrity PASS; `final/` completeness FAIL for arch_*).

**fig01 spot-check** (`research/figures/scripts/fig01_architecture.py` vs
sources and final SVG): the script's hard-coded source list (lines 106–110)
is exactly the manifest's; component labels in the final SVG
("Torchless kernel", "Block manager", "Adaptive controller", controller
loop Observe→Predict→Rank→Demote→Execute, tiers RAM/COMPRESSED/NVME SSD/
DROPPED with restore annotations) match the implementation symbols the
auditor verified in the hashed sources (e.g. `BlockManager` at
`src/block_manager.cpp:19`, `AdaptiveController::enforce_budget` at
`src/cost_model.cpp:44`, EMA `kAlpha = 0.2` at `src/cost_model.cpp:7`).
No LZ4 label appears (correct — implementation codecs are zlib/FP16/INT8,
and the SVG tier is generically "COMPRESSED (RAM)"). **Mismatch found:**
`research/figures/fig01_caption.md` describes RAM as "teal", compressed as
"crimson", SSD as "navy", dashed-teal control arrows — the v4 script's
actual palette is greige G2 / clay `#B0532F` / taupe `#6E6455` / grey
`#94A3B8` (script lines 83–86). The caption is a stale v3 text. **PARTIAL.**

---

## 5. Paper spot-check (`research/PAPER_DRAFT.md`) — 16 claims

| # | Claim (location) | Artifact | Verdict |
|---|---|---|---|
| 1 | H v2 ratio 0.804, CI [0.646, 0.952], medians 3.33/1.70/4.15 s (Abstract, §7, §10) | `workload_shift_v2_…170718.csv`, `bootstrap_c1.json` | **PASS** — 0.803649, [0.645714, 0.951763] (§2.1) |
| 2 | Adaptive 1.961× static INT8, CI [1.755, 2.180] (§7) | same | **PASS** — 1.960632, [1.754722, 2.179670] |
| 3 | Recompute 73–101× SSD, no crossover (§Abstract, §9, §11) | `crossover_…171211.csv` | **PASS for that artifact; FAIL as paper currency** — G2 rerun ratios are 54–190× (warm) so "73–101×" no longer describes the latest stored measurement (§2.8) |
| 4 | INT8 ΔPPL +0.171%, argmax 242/256 = 94.5%; FP16 +0.519%, 246/256; zlib/SSD 0.000% (§9) | `exp_f_ppl_…175541.json` | **PASS** exact (§2.3) |
| 5 | C2 1.233× (12.76 vs 10.35 s) FAIL (§8) | `exp_A_…191845.csv` | **PASS** — 1.232964 |
| 6 | C3 0.889× @50%, 0.719× @25% PASS (§8) | same + compliance def. | **PASS** under stated strict definition (0.888597/0.719186); margin definition-sensitive (§2.5) |
| 7 | Decision compute median 0.0057%, max 0.021%; H place share 34.7% (§8, §10) | Exp A CSV; H v2 CSV | **PASS** — 0.00574%/0.02139%; 34.7% (§2.5, §2.8) |
| 8 | Exp B medians (RAM 11.27, adaptive 13.49 [8.87/4.61], SSD 26.38, INT8 21.85, zlib 58.07), replan 0 tokens (§8) | `exp_B_…183432.csv` | **PASS** exact (§2.8) |
| 9 | Exp C adaptive/RAM 1.03×/1.26×/1.29× "context-growing tax" (§8, §11) | `exp_C_*.csv` via `analysis_c23456.json` | **PARTIAL/FAIL interpretation** — pooled numbers exact, but pooling is undisclosed and per-budget 2048@100% is 0.705×, contradicting the narrative (§2.8) |
| 10 | H2-low: adaptive 12.57 vs SSD 16.63 (0.756×), INT8 8.76, RAM 7.34 (§7) | `exp_h2_low_…210049.json` | **PASS** exact |
| 11 | "H2 shift trace and G2/I reruns were pending at writing" (§7); G2 logit leg pending (§9) | `exp_h2_shift_…212109.json`, `exp_g2_…213540.csv`, `exp_i_…224405.*` | **FAIL/stale** — all three completed before the paper file's mtime (22:53); H2-shift: adaptive/SSD 0.668, adaptive/INT8 1.001, token-exact |
| 12 | G2 §9 values: replay/SSD 77/74/82/93/101×; L=1024 codec 0.032<0.054<0.172<0.246<<17.3 s (§9) | `crossover_…171211.*` (= paper values); `exp_g2_…213540.*` (= 0.0427<0.0799<0.1886<0.3764<<19.92) | **FAIL provenance** — ordering right, values are the superseded crossover run's, while §13 says "rerun completed — §9 numbers" |
| 13 | Exp E warm ~3.9 GB/s @16 → ~1.9 GB/s @256 (§9) | `exp_e_…180830.csv` | **PASS** — warm/single medians 3915 → 1888 MB/s |
| 14 | Ablations: adaptive 1.684→0.882 s (8→64 tok); budget 1.479→0.840 s; "monotonically faster for every policy" (§11) | `ablations_…171733.csv` | **PARTIAL** — adaptive numbers exact; monotonic-for-every-policy **false** for static_int8 (0.872, 0.951, 1.109, 0.799) |
| 15 | zlib on FP32 KV "~0.93×, slowest restore" (§11) | no stored artifact found | **UNSUPPORTED** — `research/FINAL_PROJECT_STATE.md:68` and the matrix themselves state the 0.93× figure has no stored raw artifact (stdout/rerun only); auditor found no CSV/JSON containing it. Cannot be verified from raw files |
| 16 | Tests: 68 checks; model sha 5a139571…6bba83b; macOS 26.7.3; EMA α=0.2 (§5, §6, §16) | fresh build/tests; `shasum`; `sw_vers`; `src/cost_model.cpp:7` | **PASS** all four (§1, §2.7) |

**Missing/structural issues in the paper:**
- §13 (lines 292–294) is self-contradictory: sentence 1 says the corrected
  Exp I rerun "provides C10 evidence (matrix)" and G2 rerun completed;
  sentence 2 repeats the Exp I crash as if still open ("rerun completed/in
  progress at writing — see matrix"). The matrix says BLOCKED. Three
  mutually inconsistent statements about the same item.
- §14's blocking-items list still includes "C10 blocked on Exp I rerun" and
  the §9 G2-pending caveat — both stale (§3, C10 row).
- §15 References is an abbreviated name list (one line), not a bibliography;
  the actual verified review lives in `LITERATURE_REVIEW.md`. Acceptable as
  a draft pointer, not as a submission-ready references section.
- No numbered section is absent (§§1–16 + Abstract + Appendix all present).

---

## 6. Novelty audit

- Grep of `PAPER_DRAFT.md` for priority claims: the only "first system"
  occurrence is the negation at line 115 — `No "first system" claim is made.`
  Other "first" hits are "lossless-first" (line 89), "first block boundary"
  (line 197), "first run" (lines 292–293) — none is a priority claim.
  Line 33: "MOSAIC is not claimed state-of-the-art." §4 explicitly states
  "The broad combination is not novel" and inventories KVPR, MTDS,
  EVICPRESS, Stream2LLM, RDKV, HiFC, ShadowKV, CacheGen, LLM in a Flash as
  prior art — consistent with `RELATED_WORK_AND_NOVELTY_AUDIT.md`
  (verdict: "PARTIAL/NARROW, empirical rather than conceptual"; must-not-claim
  list includes first-adaptive/first-combination/first-CPU-offload/SOTA, none
  of which the paper asserts) and with the head of `LITERATURE_REVIEW.md`
  (27 works, VERIFIED/PARTIAL/UNVERIFIED convention, executive conclusion
  that the broad combination "is not novel in 2025–2026").
- **Residual risk (not a paper violation):** `LITERATURE_REVIEW.md`'s
  executive conclusion contains the qualified phrase "the first (§16 caveat)
  measured cost-crossover study … on vintage CPU-only hardware". That is a
  priority-flavoured claim in the review, not in the paper; the paper does
  not rely on it. If quoted elsewhere it would need the §16 caveat and
  independent verification, which this audit did not perform.

**Novelty-claims verdict: PASS for PAPER_DRAFT.md** (no "first system" or
SOTA claim; positioning matches the audit documents).

---

## 7. Overall verdict

**PARTIAL PASS — the measured core reproduces; the paper as written does not
fully match the current artifacts.**

What independently reproduced, exactly, from raw files and a fresh build:

- Clean Release build (incl. Torchless target), **68/68 tests pass**, 1 warning.
- H v2 C1 headline: ratio **0.803649**, paired-bootstrap CI **[0.645714,
  0.951763]**, INT8 ratio **1.960632** — all as claimed.
- Crossover artifact ratios 73.5–100.6×, no crossover.
- PPL: INT8 **+0.170869%**, argmax **242/256**, zlib/SSD deltas **exactly 0.0**.
- Exp J MAPE/bias for all five ops to <1e-6; agreement 1.00.
- Exp A: C2 **1.232964**, C3 **0.888597 / 0.719186**, decision-compute
  median **0.00574%** / max **0.02139%**, peaks == budgets, lossless logit 0.0.
- Exp I rerun2: all 15 JSON cell medians match the CSV; N2_b0.5
  **5.646914 vs 7.503859 s (0.752535)**.
- Model SHA-256 matches; all **63 figure source hashes + 14 script hashes**
  match their manifests; all 10 fig* export triples exist in `final/`.

What failed or could not be supported:

1. **Documentation currency (FAIL):** C10 "BLOCKED", G2 "pending", and
   H2-shift "pending" in `PAPER_DRAFT.md` (and C10 in
   `STATISTICAL_VALIDATION.md` / `EXPERIMENT_COMPLETION_MATRIX.md`) are stale
   relative to completed artifacts (`exp_h2_shift_…212109.json`,
   `exp_g2_…213540.*`, `exp_i_…224405.*`) that predate the paper's mtime.
   On the rerun2 data C10's legs pass (0.753× @tight, peaks ≤ budget);
   H2-shift gives adaptive/SSD 0.668. The docs record neither.
2. **§9 G-number provenance (FAIL):** the quoted crossover/G values are from
   the superseded `crossover_171211` run, not the G2 rerun the paper implies
   (§13). G2 ratios (54–190×) must replace "73–101×" or the crossover
   provenance must be stated.
3. **Exp C pooled ratios (PARTIAL/FAIL interpretation):** 1.03/1.26/1.29× are
   pooled-budget artefacts; per-budget 2048@100% (0.705×) contradicts the
   "context-growing tax" narrative. The pooling must be disclosed or the
   claim withdrawn.
4. **Ablation monotonicity (FAIL for one policy):** "monotonically faster for
   every policy" is false for static_int8 across block sizes.
5. **zlib ~0.93× (UNSUPPORTED):** no stored raw artifact contains this
   figure (the project's own docs concede stdout-only provenance); it cannot
   be verified from `benchmarks/results/`.
6. **Figure packaging (PARTIAL):** the 4 `arch_*` stems are absent from
   `research/figures/final/` (they live in `research/figures/architecture/`);
   the fig01 caption's colour names do not match the rendered figure.
7. **Provenance slips (PARTIAL):** the Exp B 0.0%-over-budget series claim
   is true (auditor: 0/3200) but is not in `analysis_c23456.json` as implied;
   §13 contains two contradictory Exp I status sentences.

**Bottom line:** the quantitative backbone behind C1–C8 (ratios, CIs, MAPEs,
ΔPPL, argmax counts, hashes) is accurately derived from the raw artifacts —
I found no fabricated or miscomputed headline number among the preregistered
criteria. However, the paper and validation docs are materially out of date
with respect to the three reruns completed on 2026-12-12 evening, contain
one undisclosed-pooling interpretation (Exp C), one false monotonicity
generalisation, and one unsupported measured claim (zlib 0.93×). The paper's
own §14 verdict — "PUBLICATION READINESS NOT ESTABLISHED" — is therefore
confirmed, though partly for stale reasons: updating C10/G2/H2-shift to the
rerun2 evidence would strengthen the results (C10 passes, no-crossover
widens), while fixing items 2–5 above is required before the text matches
its own artifacts.

---

## Verification addendum (post-correction) — 2026-12-12, second auditor pass

Scope: the main agent claimed to have fixed the findings of the audit above.
Every item below was re-verified independently from raw files (recomputed
medians/ratios/hashes from `benchmarks/results/`, fresh greps of the current
documents, fig01 palette sampled from the rendered PNG). No `exp_*.py` was
run. The only workspace file modified in this pass is this audit file;
`qa_check.py` was re-run for item 7 and the `FIGURE_QA_REPORT.md` it
overwrites was restored byte-identical afterwards (see item 7 note).
File mtimes at verification: PAPER_DRAFT.md 23:00, EXPERIMENT_COMPLETION_MATRIX.md
23:01, STATISTICAL_VALIDATION.md 23:01, fig01_caption.md 23:01,
analysis_c23456.json 23:01 (all after the 22:44 Exp I rerun2).

### Item 1 — C10 corrected rerun — PARTIAL (criterion fixed; documents not fully consistent)

Recomputed from `exp_i_20261212_224405.csv` (75 rows): N=2, budget=0.5 medians
(n=5 each) adaptive **5.646914 s** vs static_ssd **7.503859 s**, ratio
**0.752535** (claimed 5.647 vs 7.504, 0.753 — exact). All 15 stored
`per_cell` medians in the JSON match the CSV to <1e-9. N=2@100% adaptive
3.101949 vs ram_only 3.173126 (0.978) also verified.
Budget check: combined required = 2×(512+64)×46080 = 53,084,160 B
(`benchmarks/exp_i_conc.py:26`, budget = req_total × frac); @50% budget =
26,542,080 B. Adaptive `peak_accounted_after_switch` @N2/b0.5 is 26,542,080 B
in all 5 reps — **≤ budget (equal)**. Adaptive peaks ≤ computed budget in
all six (N × budget) cells. C10 data **PASS**.

Document state: the C10 criterion now reads **PASS** in all three documents
(`PAPER_DRAFT.md:6`, `:260`; `EXPERIMENT_COMPLETION_MATRIX.md:18`;
`STATISTICAL_VALIDATION.md:76-80`, including the N=4 tight figure
10.676/15.488 = 0.689x, which the auditor confirms: 0.689321). Paper §14 no
longer lists C10 as blocking, and §13 (lines 293–296) now states the corrected
rerun is complete.
Residual stale text (grep-verified): the matrix still carries "H2-shift trace
(running at writing)" (line 9), C5 missing="I (blocked)" (line 13), C6
"G2 pending / G2 logit leg" (line 14), and experiment-level lines 27–29
("G2 CRASHED … rerun pending", "H2-shift running at writing",
"I CRASHED … fix + rerun pending"); `STATISTICAL_VALIDATION.md:46` still
says "I-cell pending rerun". The paper itself is C10-consistent; the matrix
and statistical file are not. **Verdict: PARTIAL.**

### Item 2 — G2 ratios in paper — PARTIAL (Abstract/§11/§14 fixed; §9 FAIL)

Recomputed from `exp_g2_20261212_213540.csv`:
recompute/ssd_warm = **54.23, 72.16, 91.16, 109.83, 105.57, 189.98** at
L=64/128/256/512/1024/2048 (rounded 54/72/91/110/106/190 — exactly the
claimed sequence); range 54.23–189.98. Replay 10.48–29.95 ms/token;
SSD-warm 0.235–0.349 GB/s; L=1024 G2 restore: int8 0.0427 < fp16 0.0799 <
ssd_warm 0.1886 < zlib_ram 0.3764 << recompute 19.9155 s; lossless logit
diffs 0.0 at all L.

Paper state: Abstract (line 19–20) "54–190x … 64-2048 tokens, G2 rerun" —
**PASS**. §11 (line 266) "(54-190x, §9)" — **PASS**. §14 (line 310)
"(54-190x penalty, no crossover)" — **PASS**. §9 (lines 211–217) is
**unchanged from the pre-fix draft**: "replay 9.1–16.9 ms/token … warm SSD
0.27–0.39 GB/s; replay/SSD ratio 77/74/82/93/101× … Codec restore at
L=1024: INT8 0.032 s < FP16 0.054 s < SSD 0.172 s < zlib 0.246 s <<
replay 17.3 s. Lossless logit diffs exactly 0 (G2 logit leg pending
rerun)." These are the superseded crossover artifact's values, contradicting
the Abstract/§11/§14 of the same paper and §13's "rerun completed — §9
numbers". (§1 line 42 "~10–17 ms/token" is likewise the old crossover range,
not G2's 10.5–29.9.) **Verdict: PARTIAL — 3 of 4 required locations PASS,
§9 FAIL.**

### Item 3 — Exp C per-budget — PARTIAL (§8 fixed; residual pooled claims remain)

Recomputed adaptive/RAM median ratios per (length, budget) from
`exp_C_128_20261212_192155.csv`, `exp_C_512_20261212_193431.csv`,
`exp_C_2048_20261212_204258.csv`:

| Length | @100% | @50% | n/cell | Pooled (old def.) |
|---|---:|---:|---:|---:|
| 128+64 | 1.0311 (2.5154/2.4395) | 0.9811 (2.6296/2.6802) | 5 | 1.0320 |
| 512+128 | 1.2309 (11.6495/9.4645) | 1.4208 (14.6039/10.2786) | 5 | 1.2629 |
| 2048+128 | **0.7053 (67.3024/95.4251)** | 1.5920 (150.6614/94.6374) | 3 | 1.2910 |

Paper §8 (lines 199–207) now gives exactly this per-budget breakdown,
warns "pooled summaries in the raw JSONs must not be pooled across budgets",
and flags 2048@100% 0.705x as "(n=3 anomaly — faster than RAM-only, likely
an order/thermal artifact at n=3; not interpreted)" — **PASS for §8**,
and the pooled ratios above confirm the old 1.03/1.26/1.29 were pooling
artefacts. Residuals: §11(v) (line 276) still says "tax grows with context
(C: 1.03×→1.29×)" and `STATISTICAL_VALIDATION.md:25-26` still presents
"1.03× @128+64, 1.26× @512+128, 1.29× @2048+128 (context-growing tax)"
as corroboration, with no per-budget numbers anywhere in that file.
**Verdict: PARTIAL.**

### Item 4 — Ablation monotonic wording — PASS

Recomputed block-size medians (`ablations_20261212_171733.csv`):
static_int8 = **0.872 / 0.951 / 1.109 / 0.799** at 8/16/32/64 tokens —
non-monotonic, exactly as now stated. Paper §11 line 263: "larger blocks
faster for adaptive and SSD (adaptive 1.684->0.882 s …; SSD 2.523->1.294 s)
but non-monotonic for INT8 (0.872/0.951/1.109/0.799 s)" — reproduces the
auditor's table (adaptive 1.684/1.273/1.079/0.882; SSD 2.523/2.106/1.681/1.294).
**Verdict: PASS.**

### Item 5 — zlib 0.93x provenance — PASS (with a text garble noted)

Paper §11 line 267 now reads: "zlib on FP32 KV is near-useless (~0.93x by
baseline_check rerun, no stored artifact; slowest restore in stored G
data), slowest restore)" — the provenance qualification ("by
baseline_check rerun, no stored artifact") is present as required; the
figure remains unverifiable from stored CSV/JSON, which the text now
admits. Editorial defect: the clause is duplicated/garbled
("…in stored G data), slowest restore) — lossless tier…", lines 267–268),
and "slowest restore" is only true among RAM codecs (G2 ssd_zlib is slower).
**Verdict: PASS on provenance; garble flagged.**

### Item 6 — fig01 caption colours — PASS

`fig01_caption.md` now says RAM "(greige blocks)", compressed "in clay",
SSD "(dark taupe)", dropped "(hollow grey)", "dashed clay = control";
grep for teal/crimson/navy returns **none**. Rendered palette verified
independently: `mosaicfig/svg3.py:13-14` defines CLAY=#B0532F,
G2=#CFC6B4 (greige), TAUPE=#6E6455; `fig01_architecture.py` tier table
assigns G2→RAM, CLAY→Compressed, TAUPE→SSD; the final SVG fill counts are
#CFC6B4×34, #B0532F×27, #6E6455×19 (dominant tier colours). PNG pixel
sampling (¼-resolution of `fig01_architecture.png`, 4200×2688): greige
(#CFC6B4±tol) 1.413% of pixels, clay (#B0532F) 0.793%, taupe (#6E6455)
0.700%, slate-teal (#64748B, one subtitle text) 0.045%. Caption matches
the rendering. **Verdict: PASS.**

### Item 7 — qa_check re-run + stale "pending" grep — PARTIAL (QA pass; one stale pending remains in paper)

Re-ran `research/figures/scripts/qa_check.py` (auditor execution, exit 0):
**14/14 PASS** — every manifest (4 arch_* + 10 fig*) passes pdf/svg/png
existence, PDF header, SVG root, PNG dimensions, sources-hash and
script-hash checks; output line "14/14 PASS", manifest count 14.
Side-effect note: the script overwrites `FIGURE_QA_REPORT.md`, deleting
its manually appended verdict section; the auditor restored that file
byte-identical (sha256 f4a77fa8… before and after), so no content change
persists.
Grep: "pending at writing" in PAPER_DRAFT.md → **none** (PASS on the exact
phrase). But `grep -i pending` still finds the stale claim at line 217,
"(G2 logit leg pending rerun)" — false against the completed G2 artifact
(lossless logit diffs 0.0, §2/item 2 above) and against the paper's own §13.
(Line 232 "depending" is a substring false positive; §13 heading "blocked
items" and 1.7B "runtime-blocked" are legitimate, non-stale uses.)
**Verdict: PARTIAL — qa_check/manifests PASS; stale-pending elimination FAIL
for one remaining instance (line 217).**

### Item 8 — analysis_c23456.json B_series_C5 + C_per_budget — PARTIAL (keys present; C note is data-less with a dangling pointer)

`benchmarks/results/analysis_c23456.json` (mtime 23:01) now has top-level
keys **B_series_C5** and **C_per_budget** in addition to A/B/C/H2_low.
- B_series_C5 = {"adaptive_frac_over_budget_plus1blk": 0.0,
  "samples_per_rep": 640, "reps": 5, "note": "recomputed 2026-12-12 from
  exp_B series sidecar (0/3200 samples)"}. Auditor independently recomputed
  from `exp_B_20261212_183432_series.json` (budget fn of `exp_abc.py:178-179`):
  adaptive **0/3200 samples over budget, 0 over budget+1 block** — matches.
  **PASS for B_series_C5.**
- C_per_budget = {"note": "pooled per_policy summaries in exp_C JSONs pool
  budgets; per-budget medians recomputed 2026-12-12 (see
  STATISTICAL_VALIDATION)"} — a note only, containing **no per-budget
  numbers**. Its pointer is dangling: `STATISTICAL_VALIDATION.md` contains
  no per-budget Exp C figures (grep for 0.705/0.981/1.421/1.592/per-budget
  finds none; lines 25–26 still carry the pooled ratios). The per-budget
  values exist only in the paper §8 text (item 3) and in the raw CSVs.
  **PARTIAL for C_per_budget.**

### Addendum summary

| Item | Verdict |
|---|---|
| 1. C10 rerun + PASS in 3 docs | **PARTIAL** — data PASS (0.752535, peaks ≤ budget); criterion PASS everywhere; stale sub-lines remain in matrix (lines 9,13,14,27–29) and statistical file (line 46) |
| 2. G2 range in Abstract/§9/§11/§14 | **PARTIAL** — Abstract/§11/§14 PASS (54–190x); §9 still reports crossover 77/74/82/93/101× + "G2 leg pending" (FAIL) |
| 3. Exp C per-budget in §8 | **PARTIAL** — §8 PASS incl. 0.705x n=3 anomaly flag; pooled "1.03→1.29 tax" survives in §11(v) and STATISTICAL_VALIDATION C2 |
| 4. INT8 non-monotonic acknowledged | **PASS** — 0.872/0.951/1.109/0.799 recomputed, now stated |
| 5. zlib 0.93x provenance qualified | **PASS** — "by baseline_check rerun, no stored artifact" present (clause duplicated/garbled) |
| 6. fig01 caption colours | **PASS** — greige/clay/taupe/dashed-clay matches SVG fills and PNG pixels; no teal/crimson/navy |
| 7. qa_check + no stale pending | **PARTIAL** — qa_check 14/14 PASS; "pending at writing" gone, but line 217 "G2 logit leg pending rerun" remains stale |
| 8. analysis B_series_C5 + C_per_budget | **PARTIAL** — B_series_C5 PASS (0.0, 0/3200 recomputed); C_per_budget is a note only, pointing to per-budget numbers that STATISTICAL_VALIDATION does not contain |

**Addendum verdict:** of the eight claimed fixes, three are clean PASS
(items 4, 5, 6), five are PARTIAL with named residuals, and none is a
wholesale FAIL — every fix was at least attempted and the underlying
numbers (C10 0.752535, G2 54/72/91/110/106/190, Exp C per-budget table,
INT8 ablation series, 0/3200 B-series) all recompute correctly. The
remaining defects are consistency defects, not arithmetic ones: §9 was
not updated to G2, the pooled Exp C claim survives outside §8, and the
matrix/statistical files still carry pre-rerun status lines for C1/C5/C6
and the experiment-level summary. Until those four text locations are
aligned, the documentation does not fully match its own (correct) data.

---

## Round-2 verification addendum — 2026-12-12 (independent reviewer, round 2)

Scope: items 1–8 as tasked by the main agent, verified by the round-2
reviewer from raw files only (recomputed medians/ratios from
`benchmarks/results/` CSVs with `/usr/local/bin/python3`; fresh greps of
the current documents, mtimes PAPER_DRAFT.md / STATISTICAL_VALIDATION.md /
analysis_c23456.json 23:04:45, EXPERIMENT_COMPLETION_MATRIX.md 23:05:01).
No `exp_*.py` benchmark or build was run; the sole execution was
`qa_check.py` (item 7, with `FIGURE_QA_REPORT.md` restored byte-identical
afterwards, sha256 f4a77fa8… before and after). The only file modified in
this round is this audit file (this addendum).

### Item 1 — C10 PASS — PASS

Recomputed from `exp_i_20261212_224405.csv` (75 rows), N=2, budget_frac=0.5
(n=5 each): adaptive median makespan **5.646914 s** (5.386392, 5.646914,
5.643989, 6.307681, 8.301025) vs static_ssd **7.503859 s** (6.793918,
6.856284, 7.503859, 7.587219, 11.359571), ratio **0.752535** — claimed
5.647 vs 7.504 / 0.753 exact. At that budget static_ssd is the only other
policy run. Budget per `benchmarks/exp_i_conc.py:19,25-26`:
req_total = 2×(512+64)×46080 = 53,084,160 B, budget@50% = 26,542,080 B;
adaptive `peak_accounted_after_switch` = 26,542,080 B in all 5 reps —
**≤ budget (equal)**. (For completeness, adaptive peaks ≤ inferred budget
in all six N×budget cells.)
Grep of PAPER_DRAFT.md, EXPERIMENT_COMPLETION_MATRIX.md,
STATISTICAL_VALIDATION.md for BLOCKED / pending-rerun claims about
C10/Exp I: **none** — C10 reads PASS at `PAPER_DRAFT.md:6`, `:259`,
`EXPERIMENT_COMPLETION_MATRIX.md:18`, `STATISTICAL_VALIDATION.md:75-77`
(5.647 vs 7.504 = 0.753x). The only "blocked" hits are non-stale:
§13 heading `:290`, the historical crash narrative `:291-294` ("corrected
rerun is complete"), and 1.7B "runtime-blocked" `:283,300`.
**Verdict: PASS.**

### Item 2 — G2 ratios — PARTIAL (four named locations PASS; one residual in §1)

Recomputed from `exp_g2_20261212_213540.csv` (42 rows),
recompute/ssd_warm at L=64/128/256/512/1024/2048 =
**54.230 / 72.157 / 91.160 / 109.827 / 105.571 / 189.981** (rounded
54/72/91/110/106/190 — claimed sequence exact; range 54.23–189.98).
Replay per token = 10.628 / 10.475 / 12.031 / 16.621 / 19.449 / 29.954
ms/token. L=1024: int8_ram 0.042735 < fp16_ram 0.079916 < ssd_warm
0.188645 < zlib_ram 0.376396 ≪ recompute 19.915496 s.
Paper state: Abstract (`PAPER_DRAFT.md:19-20`) "54–190x … (64-2048 tokens,
G2 rerun)" — PASS; §9 (`:211-216`) "replay 10.6-30.0 ms/token …
54/72/91/110/106/190x … INT8 0.043 < FP16 0.080 < SSD 0.189 < zlib
0.376 ≪ replay 19.9 s … Lossless logit diffs exactly 0.0 (G2)" — PASS
(values match recomputation); §11 (`:265`) "(54-190x, §9)" — PASS;
§14 (`:308`) "(54-190x penalty, no crossover)" — PASS. Grep for
"73-101 / 77/74" in PAPER_DRAFT.md: **none**.
Residual: §1 (`PAPER_DRAFT.md:42`) still says recompute "replays prefixes
at ~10–17 ms/token" — the superseded crossover range, not G2's
10.5–29.9 ms/token. This location is outside the four named in the task,
but it is still a replay-cost claim contradicting §9, so the
"old ms-per-token range gone" condition is not fully met.
**Verdict: PARTIAL — Abstract/§9/§11/§14 PASS; §1:42 residual.**

### Item 3 — Exp C per-budget — PASS

Recomputed adaptive/RAM median ratios per (length, budget) from
`exp_C_128_20261212_192155.csv`, `exp_C_512_20261212_193431.csv`,
`exp_C_2048_20261212_204258.csv` (wall_s medians):

| Length | @100% | n | @50% | n |
|---|---:|---:|---:|---:|
| 128+64 | 1.031107 (2.515409/2.439522) | 5 | 0.981088 (2.629560/2.680248) | 5 |
| 512+128 | 1.230869 (11.649527/9.464476) | 5 | 1.420807 (14.603939/10.278623) | 5 |
| 2048+128 | 0.705289 (67.302352/95.425145) | 3 | 1.591986 (150.661412/94.637392) | 3 |

(Pooled ratios would be 1.032011 / 1.262858 / 1.290962 — the old artefact.)
`PAPER_DRAFT.md` §8 (`:199-204`) now states exactly this per-budget table,
warns pooled JSON summaries "must not be pooled across budgets", and
flags 2048@100% 0.705x as "(n=3 anomaly - faster than RAM-only, likely an
order/thermal artifact at n=3; not interpreted)". `STATISTICAL_VALIDATION.md:25`
likewise gives "@100% 1.031/1.231/0.705 (2048 n=3 anomaly, not interpreted);
@50% 0.981/1.421/1.592". Grep confirms no pooled "1.03→1.29 tax" claim
remains in either file ("1.26"/"1.29" absent; §11(v) `:274` now cites the
per-budget tight-budget figures 0.98x→1.59x with the n=3 note).
**Verdict: PASS.**

### Item 4 — Ablation monotonic wording — PASS

Recomputed block-size medians (`ablations_20261212_171733.csv`,
makespan_excl_prefill_s): static_int8 = **0.872477 / 0.951240 / 1.109227 /
0.799307** at 8/16/32/64 tokens (non-monotonic); adaptive = 1.684104 /
1.272907 / 1.078668 / 0.881962; static_ssd = 2.523349 / 2.106225 /
1.681486 / 1.293985. `PAPER_DRAFT.md` §11 (`:262`): "larger blocks faster
for adaptive and SSD (adaptive 1.684->0.882 s …; SSD 2.523->1.294 s) but
non-monotonic for INT8 (0.872/0.951/1.109/0.799 s)" — exact.
**Verdict: PASS.**

### Item 5 — zlib 0.93x provenance — PASS

`PAPER_DRAFT.md` §11 (`:266`): "zlib on FP32 KV is near-useless (~0.93x by
baseline_check rerun, no stored artifact; slowest restore in stored G
data)". The provenance qualification is present and the earlier duplicated/
garbled clause is gone; the figure admittedly has no stored artifact and
remains unverifiable from raw files, which the text now states.
**Verdict: PASS** (provenance; figure itself unsupported-by-design, as admitted).

### Item 6 — fig01 caption colours — PASS

`research/figures/fig01_caption.md:9-14` now says RAM "(greige blocks)",
compressed "in clay", SSD "(dark taupe)", dropped "(hollow grey)",
"dashed clay = control"; grep for teal/crimson/navy: **none**. Rendered
palette verified: `mosaicfig/svg3.py:13-14` CLAY=#B0532F, G2=#CFC6B4,
TAUPE=#6E6455; `fig01_architecture.py:83-85` assigns G2→RAM, CLAY→
Compressed, TAUPE→SSD; final SVG `fig01_architecture.svg` fill counts
#B0532F×36, #CFC6B4×34, #6E6455×20 (dominant tier colours). Caption matches
the rendering. **Verdict: PASS.**

### Item 7 — qa_check + "pending at writing" — PASS

Ran `research/figures/scripts/qa_check.py` (`/usr/local/bin/python3`,
exit 0): **14/14 PASS** — every manifest passes pdf/svg/png existence,
PDF header, SVG root, PNG dimensions, sources-hash and script-hash checks
(output tail: "wrote … FIGURE_QA_REPORT.md (14/14 PASS)"). The script
overwrites `FIGURE_QA_REPORT.md`; the round-2 reviewer restored it
byte-identical afterwards (sha256 f4a77fa8… before and after), so no
content change persists. Grep: "pending at writing" in PAPER_DRAFT.md →
**none**; broader case-insensitive "pending" finds only the substring in
"depending" (`:231`). **Verdict: PASS.**

### Item 8 — analysis_c23456.json B_series_C5 + C_per_budget — PASS

`benchmarks/results/analysis_c23456.json` (23:04) top-level keys include
**B_series_C5** = {adaptive_frac_over_budget_plus1blk: 0.0,
samples_per_rep: 640, reps: 5, note: "recomputed 2026-12-12 from exp_B
series sidecar (0/3200 samples)"} — independently recomputed from
`exp_B_20261212_183432_series.json` with the budget function of
`benchmarks/exp_abc.py:178-179` (req = 640×46080; switch at sample
512+64=576): adaptive **0/3200 samples over budget and 0 over budget+1
block**. **C_per_budget** now holds numeric ratios
"128+64": {100%: 1.031, 50%: 0.981}, "512+128": {100%: 1.231, 50%: 1.421},
"2048+128": {100%: 0.705, 50%: 1.592}, plus a note flagging the 2048@100%
n=3 anomaly and warning that pooled summaries must not be cited — all six
values match the item-3 recomputation rounded to 3 dp (1.031107 / 0.981088
/ 1.230869 / 1.420807 / 0.705289 / 1.591986).
**Verdict: PASS.**

### Round-2 summary

| Item | Verdict |
|---|---|
| 1. C10 PASS (5.647 vs 7.504; peaks ≤ budget; no BLOCKED/pending) | **PASS** — 5.646914 vs 7.503859 = 0.752535; peaks 26,542,080 = budget@50% |
| 2. G2 numbers in Abstract/§9/§11/§14 | **PARTIAL** — named locations PASS (54/72/91/110/106/190 recomputed); §1:42 "~10–17 ms/token" residual remains |
| 3. Exp C per-budget, pooled tax gone, 2048@100% n=3 flagged | **PASS** — per-budget table recomputed exact; §8 and STATISTICAL_VALIDATION:25 corrected |
| 4. INT8 non-monotonic acknowledged (§11) | **PASS** — 0.872/0.951/1.109/0.799 recomputed |
| 5. zlib 0.93x provenance qualified | **PASS** — "by baseline_check rerun, no stored artifact" |
| 6. fig01 caption colours = rendered palette | **PASS** — greige/clay/taupe; no teal/crimson/navy |
| 7. qa_check PASS count; no "pending at writing" | **PASS** — 14/14; phrase absent (report restored byte-identical) |
| 8. analysis B_series_C5 (0/3200) + C_per_budget numeric | **PASS** — 0.0 frac recomputed 0/3200; six ratios match item 3 |

**Round-2 verdict: 7 PASS, 1 PARTIAL (item 2, single residual line
`PAPER_DRAFT.md:42`), 0 FAIL.** All eight previously flagged arithmetic
claims recompute correctly from raw files; the previous addendum's five
PARTIALs on items 1, 3, 7, 8 are now resolved, and item 2's §9 failure is
resolved. The sole remaining defect is the stale "~10–17 ms/token" replay
range in §1, which should read ~10.5–29.9 ms/token (G2) to match §9.
