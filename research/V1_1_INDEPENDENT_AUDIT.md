# MOSAIC v1.1 — Independent Final Audit

**Auditor role:** final independent auditor (subagent, read-only except this
report and a temporary `build_audit3/` build dir, deleted after use).
**Date of audit:** 2026-12-13. **Working tree audited:** branch
`research/v1.1-improvements` at `587a30b`. No `exp_*.py` benchmarks were run;
all recomputations are read-only Python/pandas from stored raw CSV/JSON.
Nothing was pushed by this audit (`git ls-remote` / `gh repo view` used
read-only).

Overall: **v1.1 claims are supported by the artifacts**, with two caveats
marked PARTIAL below (§6 release state is stale in the doc; the C9 oracle is a
labelled estimate approximation, correctly labelled in the paper). Frozen
v1.0 raw evidence is intact.

| # | Item | Verdict |
|---|---|---|
| 1 | Frozen v1.0 integrity | **PASS** (one flagged non-issue, §1.3) |
| 2 | Clean Release build + tests | **PASS** |
| 3a | C9 oracle recompute | **PASS** (as labelled ESTIMATE; method ≈ §5.3, §3.1) |
| 3b | Exp D medians | **PASS** |
| 3c | Selective quantization / C7 | **PASS** (none passes, as claimed) |
| 3d | C8 v2 MAPE | **PASS** (v2 worse than v1, as claimed) |
| 3e | B2 traces | **PASS** |
| 3f | 1.7B probe | **PASS** for wall times/token equality; PARTIAL for the "~20–50× slower" gloss (§4F) |
| 4 | Paper v1.1 addendum numbers + claim grep + v1.0 paper unchanged | **PASS** (F gloss caveat) |
| 5 | Figures fig08/fig09 manifests | **PASS** |
| 6 | Release / remote state | **PARTIAL** — commands safe, no push occurred, but a remote + empty private GitHub repo now exist contrary to the doc/task premise (§6) |

---

## 1. FROZEN V1.0 INTEGRITY — PASS

### 1.1 Tag / branch

```
$ git log --oneline -3
587a30b v1.1: C9 oracle, Exp D subset, B secondary traces, selective quantization (C7 still FAIL), C8 v2 refit rejected, 1.7B probe, fig08/fig09
144094b mosaic-v1.0: frozen research baseline

$ git tag -l
mosaic-v1.0

$ git rev-list -n1 mosaic-v1.0
144094beb72e4b574829a01dfb143e0a4b8b8671
$ git rev-parse 144094b
144094beb72e4b574829a01dfb143e0a4b8b8671
```

- Annotated tag `mosaic-v1.0` points to `144094beb72e…` = claimed `144094b`. **Confirmed.**
- `git branch --contains mosaic-v1.0`: `main` and `* research/v1.1-improvements`.
  `git merge-base --is-ancestor mosaic-v1.0 research/v1.1-improvements` → YES:
  the v1.1 branch contains the frozen commit. `main` remains at `144094b`.

### 1.2 Checksums (`research/V1_RELEASE_CHECKSUMS.txt`, 180 entries)

Recomputed SHA-256 for `research/PAPER_DRAFT.pdf` plus 5 files drawn with
`random.seed(42)` / `random.sample(entries,5)`:

| File | Expected = actual | Match |
|---|---|---|
| `research/PAPER_DRAFT.pdf` | `f5d18ae67134754bb1026912d53410b25c4504250055e721d43b990270c62af5` | ✓ |
| `benchmarks/results/exp_C_2048_20261212_204258.json` | `afd856c2630c2b6626130f0bba71171f7a436dca341b6b10fe29dd51caddf11a` | ✓ |
| `benchmarks/results/exp_h2_low_adaptive_0_decisions.csv` | `84989eea05d84c0d562e23851f015dbcbc562088dc832299afb8a7a0834c6f2c` | ✓ |
| `src/hwinfo.cpp` | `fae428276d83e3dbc60f2a940fe25801740868d1caa19ac2b9ccd38da519da49` | ✓ |
| `benchmarks/results/pilot2_20261212_164602.csv` | `1779888696779feacc629b16b0f1cba62fec5f34908c745a6c6d137f4eaa2b4b` | ✓ |
| `benchmarks/results/exp_h2_shift_static_int8_4_decisions.csv` | `72e952c639765e1deb525d9bedfc80a4cee00d4d495d2ac2a35553f9c3376821` | ✓ |

Full sweep (stronger than required): **180/180 entries match, 0 mismatches,
0 missing.**

### 1.3 Changes under `benchmarks/results/` since freeze

`git diff --name-status mosaic-v1.0 HEAD -- benchmarks/results/` — **17 paths,
all `A` (added), zero `M` (modified), zero `D`:**

```
A benchmarks/results/analysis_c9_c8v2.json
A benchmarks/results/exp_17b_probe_20261213_103935.json
A benchmarks/results/exp_17b_probe_run.log
A benchmarks/results/exp_B2_25to100_20261213_102540.csv
A benchmarks/results/exp_B2_25to100_20261213_102540.json
A benchmarks/results/exp_B2_25to100_20261213_102540_series.json
A benchmarks/results/exp_B2_50to15_20261213_103651.csv
A benchmarks/results/exp_B2_50to15_20261213_103651.json
A benchmarks/results/exp_B2_50to15_20261213_103651_series.json
A benchmarks/results/exp_b2_run.log
A benchmarks/results/exp_d_20261213_100940.csv
A benchmarks/results/exp_d_20261213_100940.json
A benchmarks/results/exp_d_run.log
A benchmarks/results/exp_f_selective_20261213_101411.json
A benchmarks/results/exp_f_selective_run.log
A benchmarks/results/exp_j_v2_20261213_104438.json
A benchmarks/results/v11_queue.log
```

Every one is a new timestamped v1.1 artifact. **No raw v1.0 `exp_*.csv/json`
evidence was modified** (independently corroborated by the 180/180 checksum
sweep, which covers the frozen raw files).

**Flagged item — `benchmarks/results/analysis_c23456.json`:**
per the audit brief this file was legitimately updated post-freeze with
`C_per_budget`/`B_series` fields during remediation. In the git history
actually present it is **not modified in `mosaic-v1.0..HEAD`**: `git log`
shows it touched only by the freeze commit `144094b`, and its SHA-256 is
identical at tag, at HEAD, and on disk
(`8e3d2c4f0139ea851829c44790619103bad663c6f6b0356501fe52f83b7f4067`, matching
`V1_RELEASE_CHECKSUMS.txt:155`). Its keys include `B_series_C5` and
`C_per_budget`. So the remediation update was already inside the freeze
(and its checksum list), not a post-freeze edit. Flagged as instructed; judged
**not a violation** — it is a derived analysis output, not raw evidence, and
in any case it is byte-identical to its frozen state.

Non-results changes in the same range are also legitimate v1.1 additions
(`benchmarks/{analysis_c8v2_remeasure,analysis_c9_c8v2,exp_17b_probe,exp_b2,exp_d,exp_f_selective}.py`,
figures fig08/fig09 regeneration, research docs) — no `src/`/`include/`
changes.

## 2. BUILD / TESTS — PASS

Clean build in a fresh `build_audit3/` (since deleted):

```
cmake -S . -B build_audit3 -DCMAKE_BUILD_TYPE=Release   # exit 0
cmake --build build_audit3 -j                            # exit 0, incl. torchless target
```

Produced `mosaic_tests`, `hw_probe`, `libmosaic.dylib`, `libq8.dylib`
(vendored Torchless AVX2 target built). One compiler warning only
(`tests/test_main.cpp:170` unused variable `nlayers`).

```
$ ./build_audit3/mosaic_tests
… (68 PASS lines) …
68 passed, 0 failed                      # exit 0

$ ./build_audit3/hw_probe
{"cpu_brand":"Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz","physical_cores":6,
 "logical_cores":12,"ram_bytes":17179869184,"avx2":true,"avx512f":false,
 "f16c":true,"fma":true,…,"accel_kernel_ok":true,"memcpy_gbps":7.280,…}
pressure_ratio=0.4830 …                  # exit 0

$ ctest --test-dir build_audit3 -V
1/1 Test #1: mosaic_tests … Passed      # 100% tests passed out of 1
```

Counts: **68 checks passed, 0 failed** (matches paper §16 "68 checks").

## 3. RECOMPUTATION FROM RAW ARTIFACTS

### 3.1 C9 oracle — PASS (labelled estimate; method matches §5.3 in concept)

Replicated `benchmarks/analysis_c9_c8v2.py` logic read-only on
`benchmarks/results/workload_shift_v2_20261212_170718.csv` (35 rows,
7 policies × 5 reps): per-rep common decode = median residual
(`makespan_excl_prefill − switch sums`) across lossless policies; ample-phase
best = min mean switch cost over all statics (RAM-only won every rep);
tight-phase lossless best = min(static_ssd, static_recompute) (SSD won every
rep); tight-phase any-policy best adds static_int8. Trace gives
`n_ample=3, n_tight=4` of 7 switches per rep.

| Rep | Common decode (s) | Oracle lossless est. (s) | Oracle any est. (s) | Adaptive (s) |
|---:|---:|---:|---:|---:|
| 0 | 1.3454 | 4.2816 | 2.1183 | 3.9149 |
| 1 | 0.9597 | 2.9955 | 1.5481 | 3.9291 |
| 2 | 0.8893 | 2.8825 | 1.3737 | 2.8735 |
| 3 | 1.0667 | 3.1779 | 1.7043 | 3.3340 |
| 4 | 0.8619 | 2.6450 | 1.3606 | 2.6758 |
| **Median** | — | **2.9955 → 2.996 s** | **1.5481 → 1.548 s** | **3.3340 s** |

- adaptive / lossless-oracle = 3.333984 / 2.995501 = **1.1130 → 1.113** ✓ (claim ~1.113, ≤1.15 PASS)
- adaptive / any-policy oracle = **2.1536 → 2.154** ✓ (claim 2.154 FAIL)

Exact agreement with stored `benchmarks/results/analysis_c9_c8v2.json`.

**Method vs `research/EXPERIMENT_DESIGN.md` §5.3** ("per-phase best measured
static, switched exactly at phase boundaries with free switching; per-block
greedy oracle as second optimistic bound"): the implementation matches the
§5.3 *primary-oracle concept* — best static per budget phase with free
switching. It deviates in mechanics: per-phase *switch-cost averages* from
aggregate switch sums plus a median common-decode residual are used because
per-switch records were not stored; the script docstring and the JSON `method`
field label this an approx. “LABELLED ESTIMATE, not a measured run”, and the
paper addendum §A repeats “labelled ESTIMATE”. The script's
`optimistic_min_policy_s` (per-workload min static) is an additional bound,
distinct from §5.3's per-block greedy oracle, and is not the basis of the C9
PASS. Verdict: **conceptually faithful to §5.3, with a disclosed estimation
approximation** — the PASS claim is properly qualified (lossless oracle only;
any-policy oracle fails and is reported).

### 3.2 Exp D — PASS (`exp_d_20261213_100940.csv`, 60 rows)

Medians of `wall_s` per (block, budget, policy), n=5 per cell,
`argmax_match = 128` in all 60 runs:

| Block | Budget | Adaptive median (s) | SSD median (s) | Adaptive/SSD |
|---:|---:|---:|---:|---:|
| 16 | 25% | 120.66 | 205.71 | 0.587 |
| 16 | 50% | 71.84 | 186.44 | 0.385 |
| 64 | 25% | 49.44 | 69.34 | 0.713 |
| 64 | 50% | 35.67 | 66.78 | 0.534 |
| 256 | 25% | 31.86 | 38.94 | 0.818 |
| 256 | 50% | 21.20 | 34.93 | 0.607 |

Adaptive < SSD in **all 6 cells** ✓. Paper spot values verified exactly:
bs16@25% **120.7 vs 205.7 s** ✓; bs256@50% **21.2 vs 34.9 s** ✓.
(JSON config confirms prompt 1024 + gen 128, subset {16,64,256}×{50,25}%,
recompute arm not run.)

### 3.3 Selective quantization — PASS (`exp_f_selective_20261213_101411.json`)

Recomputed ΔPPL vs RAM (PPL 645.0343) and C7 rule (argmax ≥251/256 AND ΔPPL ≤+2%):

| Arm | ΔPPL recomputed | Stored ΔPPL | Argmax vs RAM | Saved frac | C7 pass |
|---|---:|---:|---:|---:|---|
| int8_full | +0.1709% | +0.1709% | 242/256 (94.5%) | 0.7448 | **No** |
| int8_Konly | +0.5905% | +0.5905% | 249/256 (97.3%) | 0.3724 | **No** |
| int8_Vonly | −0.2834% | −0.2834% | 245/256 (95.7%) | 0.3724 | **No** |
| int8_halfblocks | +1.0331% | +1.0331% | 245/256 (95.7%) | 0.3724 | **No** |

All ΔPPL legs pass ≤+2%; **every arm fails the argmax leg (≥251)** — none
passes C7 ✓, as claimed. (JSON includes a transparent `saved_frac_correction`
note: first-pass saved-frac bug corrected from codec layout; ΔPPL/argmax
unaffected — auditor reproduced ΔPPL from stored PPLs independently.)

### 3.4 C8 v2 — PASS (`exp_j_v2_20261213_104438.json` + held-out cells in `exp_j_20261212_180745.json`)

Recomputed predictions `t = a·(L·46080) + b·30·(L/block)` from stored
`rates_v2` against the stored held-out cells:

| Op | n | MAPE v2 recomputed | Stored v2 | MAPE v1 (from stored `pred_s`) |
|---|---:|---:|---:|---:|
| int8 | 5 | **29.4801%** | 29.4801% | 26.6049% |
| fp16 | 3 | **3.4542%** | 3.4542% | 3.3366% |
| zlib | 3 | **9.5707%** | 9.5707% | 3.1832% |

Claimed int8 **29.5%** ✓. **v2 is worse than v1 on all three ops** ✓
(per-block term norm: int8 a=7.274842e-10, b=2.960141e-14). “v2 rejected,
C8 remains FAIL” is supported.

### 3.5 B2 traces — PASS

Medians of `wall_s` recomputed directly from CSVs (n=5/policy; lossless
logit_maxdiff = 0.0 and argmax 128/128 for adaptive/SSD/zlib/RAM in both):

| Trace | Adaptive | SSD | INT8 | zlib | RAM-only (ref) |
|---|---:|---:|---:|---:|---:|
| 25%→100% (`exp_B2_25to100_20261213_102540.csv`) | 20.004 | 27.482 | 16.535 | 58.198 | 9.554 |
| 50%→15% (`exp_B2_50to15_20261213_103651.csv`) | 16.219 | 27.261 | 16.827 | 56.348 | 9.941 |

Matches addendum §C rounded values (20.0/27.5/16.5/58.2; 16.22/16.83/27.3/56.3) ✓.
Adaptive `time_to_replan_tokens = 0` in all reps of both traces ✓.
Note: total gen is 128 with the budget step at gen-token 64 (JSON config);
addendum “@gen64” denotes the switch point, consistent with the artifact.

### 3.6 1.7B probe — PASS for measured values

`exp_17b_probe_20261213_103935.json`: RAM-only wall **80.517 s** (paper 80.5 ✓),
adaptive **74.909 s** (paper 74.9 ✓), first-8 tokens **identical** in both arms
(`[6511, 98, 98, 40275, 6643, 84, 216, 96]`) ✓. Adaptive/RAM wall ratio 0.930.
This is a single-run feasibility probe, labelled as such — no stronger claim
is made in the artifact.

## 4. PAPER V1.1 (`research/PAPER_DRAFT_V1_1.md` addendum A–G) — PASS

The v1.1 file is byte-identical to `PAPER_DRAFT.md` up to line 348, plus the
addendum (lines 349–400). Number-by-number check against §3 artifacts:

| Addendum | Claim | Recomputed | Verdict |
|---|---|---|---|
| A | lossless oracle median 2.996 s; adaptive/oracle 1.113× PASS | 2.9955 s; 1.1130 | ✓ |
| A | any-policy oracle 1.548 s; 2.154× FAIL | 1.5481 s; 2.1536 | ✓ |
| B | bs16@25% 120.7 vs 205.7 s; bs256@50% 21.2 vs 34.9 s; adaptive beats SSD every cell; all token-exact 128/128 | 120.66/205.71; 21.20/34.93; 6/6 cells; 60/60 runs argmax 128 | ✓ |
| C | 25→100: 20.0 / 27.5 / 16.5 / 58.2 s, replan 0; 50→15: 16.22 vs INT8 16.83, SSD 27.3, zlib 56.3; logit 0.0 lossless | §3.5 table | ✓ |
| D | Konly +0.591% 249/256 (97.3%, needs ≥251); Vonly −0.283% 245; halfblocks +1.033% 245; none passes C7; saved best 37% vs 74% full | +0.5905/249; −0.2834/245; +1.0331/245; 0.3724/0.7448 | ✓ |
| E | int8 MAPE 29.5% (v1 26.6%); fp16 3.5% (v1 3.3%); zlib 9.6% (v1 3.2%); v2 rejected | 29.48/26.60; 3.45/3.34; 9.57/3.18 | ✓ |
| F | RAM-only 80.5 s, adaptive 74.9 s, first-8 identical | 80.517 / 74.909 / identical | ✓ (see gloss note) |
| G | C9 PASS (lossless, labelled estimate); C10 PASS 0.753× N=2 tight; C7/C8 remain FAIL | C9 §3.1; C10 spot-check: corrected `exp_i_20261212_224405.csv` N=2 @50% adaptive/SSD median ratio = 5.646914/7.503859 = **0.7525 → 0.753** ✓ | ✓ |

**F gloss (PARTIAL):** “~20–50× slower per cell than 135M” is not derivable
from the probe JSON alone (no 135M comparator cell stored in it). It is
hedged (“~”, feasibility context) and does not affect any criterion verdict,
but strictly it is an unverified magnitude estimate, not a recomputed number.

**Unsupported-claim grep** (`first`, `state of the art`, `publication ready`):
no positive unsupported claims. Hits are negations/context only:
“MOSAIC is not claimed state-of-the-art” (l.33), “No ‘first system’ claim is
made” (l.115), publication readiness explicitly “not claimed” (l.7) /
“PUBLICATION READINESS NOT ESTABLISHED” (§14); addendum's only hit is
“first-8 generated tokens” (the measured token check). **PASS.**

**v1.0 paper unchanged:** `git diff mosaic-v1.0 HEAD -- research/PAPER_DRAFT.md`
is **empty (0 bytes)** ✓.

## 5. FIGURES — PASS

Recomputed SHA-256 of every manifest source + script vs current files:

- **fig08** (`fig08_pressure_lengths_manifest.json`): script hash ✓; all 5
  sources match manifest hash, byte count, and row count
  (exp_A 15221 B/90 rows, exp_B 5047 B/25, exp_C_128 6719 B/40,
  exp_C_512 6848 B/40, exp_C_2048 4253 B/24) ✓. Exports pdf/svg/png exist.
- **fig09** (`fig09_concurrency_manifest.json`): script hash ✓; sole source
  `benchmarks/results/exp_i_20261212_224405.csv` hash
  `78973bc1…beaab` ✓ (7337 B, 75 rows) — i.e. the **corrected rerun, not the
  truncated `220809` run** ✓ (manifest note states this explicitly; the
  truncated 220809 file remains in the frozen set, untouched). Exports
  pdf/svg/png exist; PNG is newly added in v1.1, fig08 pdf/svg regenerated
  (png byte-identical in git, present on disk).

## 6. RELEASE — PARTIAL

- **`git remote -v` is NOT empty (FAIL vs task/doc premise):**
  ```
  origin  https://github.com/YuvrajSinghBhadoria2/mosaic.git (fetch)
  origin  https://github.com/YuvrajSinghBhadoria2/mosaic.git (push)
  ```
  `research/PRIVATE_RELEASE_READINESS.md` (“verified 2026-12-12: Remote: none
  configured. No MOSAIC repository exists…”) is therefore **stale**.
- **No push occurred (PASS):** locally there are no `refs/remotes/`, no
  `FETCH_HEAD`, no upstream tracking; `git ls-remote origin` returns empty.
  Read-only `gh repo view YuvrajSinghBhadoria2/mosaic --json
  visibility,url,isEmpty,pushedAt` → `{"isEmpty":true,"pushedAt":
  "2026-12-13T04:47:53Z","visibility":"PRIVATE"}`: an **empty private**
  repository was created 2026-12-13, but no code/branches/tags have been
  pushed to it.
- **Commands in `PRIVATE_RELEASE_READINESS.md` are safe (PASS):** repo
  creation uses `--private` with `--push=false`, instructs verifying
  visibility = `private` before any push, and contains no `--public` anywhere.
  Caveat: step 1 (`gh repo create …`) must not be re-run blindly now that the
  empty repo already exists; update the doc's “current state” section before
  the authorized push.

## 7. OVERALL VERDICT

- **Frozen v1.0 integrity: intact.** Tag `mosaic-v1.0` = `144094b`, contained
  in `research/v1.1-improvements`; 180/180 frozen checksums reproduce,
  including `PAPER_DRAFT.pdf`; `PAPER_DRAFT.md` diff vs freeze is empty;
  under `benchmarks/results/` the v1.1 commit adds 17 new files and modifies
  none (`analysis_c23456.json` flagged per brief but byte-identical to its
  frozen, checksum-listed state — its `C_per_budget`/`B_series_C5` fields were
  already in the freeze).
- **Build/tests: PASS** — clean Release build incl. Torchless target,
  68/68 checks, `hw_probe` runs.
- **Every quantitative v1.1 addendum claim (A–G) reproduces from raw
  artifacts** to the stated rounding, including the negative/blocked verdicts
  (C7 still FAIL for all selective schemes; C8 v2 MAPE int8 29.48% worse than
  v1 26.60%, v2 rightly rejected). C9 PASS is real but rests on a disclosed
  aggregate-switch ESTIMATE of the §5.3 per-phase oracle — labelled as such in
  script, JSON, and paper, with the any-policy FAIL reported alongside.
- **Only PARTIAL item:** release state. A remote and an empty *private*
  GitHub repo now exist (doc premise outdated), but no push has occurred and
  the documented commands remain private-only. Update
  `PRIVATE_RELEASE_READINESS.md` current-state text before any authorized push.

**Conclusion: the v1.1 claims are supported.** The one gloss not derivable
from its artifact (“~20–50× slower” 1.7B comparison, addendum §F) is hedged
context, not a criterion-bearing number.
