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

---

## Round-4 verification (v1.1 round-2 additions) — independent subagent

**Scope:** only the v1.1 round-2 additions (HEAD `d165017`), verified from
raw files/execution; no main-agent claim taken on trust. No `exp_*.py`
benchmark was run except the two named probes: `benchmarks/probe_c4.py`
(item 2) and one short inline tiered-ample spot-check (item 3, 1 rep/arm,
labelled spot-check, not a reproduction). Nothing pushed. The C4 probe's
generated timestamped JSON was read, recorded below, then removed so the
only intended modification is this append.

| # | Item | Verdict |
|---|---|---|
| 1 | Frozen tag + results diff + remote state | **PASS** (frozen/remote-match; main-merge divergence flagged below) |
| 2 | C4 probe rerun + tests | **PASS** |
| 3 | C2 demoted-set diff + 1.020 arithmetic/plausibility | **PARTIAL** (diff PASS; arithmetic PASS conditional on supplied medians; medians/rerun artifact not in cited file) |
| 4 | Selective v2 (C7) | **PASS** on argmax/ΔPPL/C7-FAIL; **PARTIAL** on saved-frac correction-note location (see §4) |
| 5 | C8 v3 MAPE (int8) | **PASS** (27.0% reproduced; worse than v1) |
| 6 | Paper addendum H/I numbers | **PARTIAL** (all four numbers/contexts correct; provenance flags in §3/§6) |

### R4-1. Frozen integrity + remote — PASS (with main-divergence note)

- `git rev-parse 'mosaic-v1.0^{commit}'` →
  `144094beb72e4b574829a01dfb143e0a4b8b8671` — exactly the required hash.
  Annotated tag object is `5a74503c2a58cad87b04f43be75f107d3d7e4667`.
- `git diff mosaic-v1.0 HEAD --name-status -- benchmarks/results/`:
  **23 paths, all `A` (added), 0 `M`, 0 `D`** (stat: 23 files,
  1717 insertions). No modified/deleted v1.0 artifacts — no FAIL paths.
  Added round-2 files include `exp_f_selective2_20261213_122126.json`,
  `exp_j_v3_20261213_122347.json`, `probe_c4_20261213_122726.json`.
- `git ls-remote origin` matches local heads exactly:
  `origin/main` = local `main` = `1406f9a2c0b885908db85cf6e17e22ac041c6b59`;
  `origin/research/v1.1-improvements` = local branch/HEAD =
  `d16501733e055980aa84c4f6a4d4ffad6f08ad29`; tag refs also match.
- **Actual main state (honest report):** `main` *has* advanced via PR #1
  merge commit `1406f9a` (“Merge pull request #1 …”), but its parents are
  `144094b` (old main) and `ad31fef` (branch tip at merge time) — **not**
  current HEAD. `HEAD` is therefore not an ancestor of `main`, and `main`
  lacks the 3 round-2 commits (`0386025`, `38ada86`, `d165017`;
  `git diff HEAD main` = 15 files, incl. the C2 driver change, C4 probe,
  selective-v2 and C8-v3 artifacts). “Main contains the branch” is true
  only for the branch as of `ad31fef`, not for `d165017`.

### R4-2. C4 probe + tests — PASS

- Tests: `./build/mosaic_tests` (existing build; no `build_audit3/`
  present) → **`70 passed, 0 failed`**, exit 0, including
  `PASS C4 decision durations recorded for p95`.
- Probe (default `python3` shim lacked numpy; reran as
  `PATH=/usr/local/bin:$PATH python3 benchmarks/probe_c4.py`, exit 0):
  - Auditor rerun: `wall_s=6.0706315860152245`,
    `decision_compute_seconds=0.004166`, `decision_calls=20`,
    `decision_p50_s=0.000289`, **`decision_p95_s=0.000431`** (0.431 ms),
    `decision_mean_s=0.000208`, `decision_log_rows=390`,
    **`per_decision_amortized_us=10.682051282051283`**,
    **`compute_frac_of_wall=0.0006862547893034919`** (0.0686%).
  - Stored claim (`probe_c4_20261213_122726.json`): p95 `0.00044` s,
    amortized `10.356410256410257` µs,
    frac `0.0006058650287516428` (0.0606%), wall `6.666501297033392` s.
  - Rerun is within run-to-run timing noise of the stored values and far
    under the C4 thresholds in `research/EXPERIMENT_DESIGN.md` §C4
    (≤2% of e2e **and** per-decision p95 ≤5 ms) on either run.

### R4-3. C2 fix (driver diff + 1.020 plausibility) — PARTIAL

- `git diff mosaic-v1.0 HEAD -- python/mosaic_driver.py` — the only
  functional change is the demoted-set cache:
  1. `Session.__init__`: `self._demoted = set()` (`(layer, blk)` cache);
  2. `snapshot_active`: `self._demoted.discard((l, b))` after a RAM put;
  3. `materialize_prefix`: fast-path `if not self._demoted: return`, and
     the per-block `self._meta(...)` tier check replaced by
     `(l, b) not in self._demoted` membership;
  4. `place_block`: after placement, `self._demoted.add((l, blk))` when
     the block's meta tier ≠ RAM (window zeroed, as before), else
     `discard`.
  No protocol/threshold/policy-map/budget/token-feeding changes
  (`decode_tiered` untouched by the diff).
- Token-path equivalence when the demoted set is empty: under the v1.0
  code `materialize_prefix` queried meta per (layer, block) and skipped
  every RAM block (no window writes); the new fast-path returns without
  writes — same tokens, provided the cache invariant holds. Caveat
  (noted, not observed as a failure in the tiered protocol): the cache
  is maintained only in `place_block`/`snapshot_active`; demotion via
  `place_dormant`, direct `mosaic_move_block`, or external
  `mosaic_enforce_budget` would bypass it. In `decode_tiered` demotion
  occurs only through `place_block`, so the invariant holds there.
- Arithmetic: `8.019 / 7.859 = 1.020358824277898 → 1.020` ✓ — consistent
  **conditional on those medians**. However, the medians `8.019`/`7.859`
  do **not** appear in `research/V1_1_RESEARCH_IMPROVEMENTS.md` (which
  states only “1.020x PASS”, l.47), nor in `PAPER_DRAFT_V1_1.md` l.408 or
  `STATISTICAL_VALIDATION.md` l.22, and no stored ample-rerun
  CSV/JSON is among the round-2 results additions. Provenance gap.
- Spot-check (1 rep/arm, prompt 512 + gen 128, block 64, threads 4,
  ample budget `(512+128)*46080 = 29491200` B; **not** the 5-rep
  reproduction): `ram_only` wall `9.599009979981929` s, `adaptive`
  `10.001081416965462` s → **ratio 1.0418867610120237**; both gen_len
  128, first-8 tokens identical (`[81, 280, 98, 90, 216, 89, 254, 84]`).
  A ~1.04 single-rep ratio makes a 5-rep median of 1.020 plausible
  (same ≤1.05 ample regime), but does not reproduce it.

### R4-4. Selective v2 — PASS on C7-FAIL numbers; PARTIAL on correction note

Recomputed from `benchmarks/results/exp_f_selective2_20261213_122126.json`
(RAM PPL `645.0342535573567`):

| Arm | PPL | ΔPPL stored = recomputed | argmax vs RAM | C7 (Δ≤+2% AND ≥251) |
|---|---:|---:|---:|---|
| int8_Konly80 | 650.6181050623745 | **+0.8656674392441888%** | **249** | FAIL (249 < 251) |
| int8_err20 | 644.0666337389034 | **−0.15001060999735305%** | **248** | FAIL (248 < 251) |

Both arms pass the ΔPPL leg and fail the argmax leg → **C7 still FAIL**,
exactly as claimed. (Argmax counts are the stored integers; ΔPPL was
recomputed from stored PPLs.)
Saved-frac note: the v2 JSON has only a `note` field (“saved fractions:
Konly80 ~0.45 …, err20 ~0.60; see script for exact splice logic”) — there
is **no** `saved_frac_correction` field in the v2 JSON. That explicit
correction note exists in the v1 file
`exp_f_selective_20261213_101411.json`: “first pass read meta ram_bytes
after demote loop (returned 0); corrected from codec layout (4+192)B vs
768B per row. dPPL/argmax values unaffected.”

### R4-5. C8 v3 MAPE (int8) — PASS

Recomputed from stored held-out cells in
`benchmarks/results/exp_j_20261212_180745.json` using `rates_v3` in
`exp_j_v3_20261213_122347.json` (int8 `a=1.5010400659057878e-10`,
`b=1.0701614752369232e-05`), i.e.
`pred = a*(L*46080) + b*(30*(L//block))`, MAPE = mean |pred−actual|/actual:

- int8 (n=5): **MAPE recomputed 27.014657616838722%** = stored
  `MAPE_pct_v3` exactly (bias −27.014657616838722%) → claimed **27.0%** ✓.
- Worse than v1: stored `MAPE_pct_v1 = 26.604933202865816%` → v3 is
  worse by ~0.41 pp ✓ (also worse than v1 for fp16 10.693% vs 3.337%
  and zlib 7.118% vs 3.183% on the same held-out cells, recomputed
  identically). “v3 rejected, C8 remains FAIL” supported.

### R4-6. Paper addendum H/I (`research/PAPER_DRAFT_V1_1.md` ll.403–416) — PARTIAL

| String | Location/context | Check |
|---|---|---|
| `1.020` | l.408, §H: “Re-measured ample ratio (same protocol, reps 5 randomized): 1.020x. The v1.0 C2 FAIL stands for the v1.0 driver; the v1.1 driver passes C2.” | Correct context; ratio arithmetically consistent (§R4-3) but provenance-flagged (no medians/rerun artifact stored). |
| `0.44 ms` | l.404, §H: “C4 p95 now instrumented (0.44 ms/call, 10.4 us/decision amortized, 0.061% of wall — both legs pass)” | Matches stored probe (0.00044 s, 10.356 µs, 0.0606%) and auditor rerun (§R4-2); “both legs” = ≤5 ms p95 and ≤2% (DESIGN §C4), under the per-call instrumented definition stated in `V1_1_RESEARCH_IMPROVEMENTS.md` ll.42–43 but not repeated in §H. |
| `249/256` | l.412, §I: “Konly80 argmax 249/256, err20 248/256 — still below the 251 threshold” (also l.379, §D, for the distinct v1 `int8_Konly` arm) | Both contexts correct and distinct; matches §R4-4. |
| `27.0%` | ll.414–415, §I: “held-out MAPE int8 27.0% / fp16 10.7% / zlib 7.1%, all worse than v1” | Matches recomputation (§R4-5): 27.0147 / 10.6933 / 7.1175 vs v1 26.6049 / 3.3366 / 3.1832. |

**Flagged unsupported/undocumented claims in §H:** (i) “0.82 s of 0.89 s
overhead” profiling figure (l.406; also `V1_1_RESEARCH_IMPROVEMENTS.md`
l.45) — no profiling artifact was located in the tree; (ii) the 5-rep
ample rerun behind `1.020x` — no stored rerun artifact/medians located
(§R4-3). Neither undermines the four checked numbers' contexts, but
both are provenance gaps. No other unsupported claim found in H/I;
both sections correctly keep C7/C8 as FAIL.

### R4 overall

**PARTIAL.** Frozen v1.0 integrity is intact (tag hash exact; results
diff additions-only) and `git ls-remote origin` matches every local
head — but `main` (merge `1406f9a`) contains the branch only as of
`ad31fef`, not round-2 HEAD `d165017`. The C4 claim is independently
reproduced (tests 70/70; probe p95 0.431 ms, 10.68 µs amortized,
0.0686% on rerun). The C2 driver diff is exactly the demoted-set cache
with no protocol/token-path change when nothing is demoted, and
`8.019/7.859 = 1.020359 → 1.020` is arithmetically correct with a
1-rep spot-check ratio of 1.0419 making it plausible — however the
medians and the 5-rep rerun artifact are not stored in the cited
files, so the 1.020x PASS itself is **not independently reproducible
from the tree**. Selective-v2 (249/248, ΔPPL +0.866%/−0.150%) and
C8-v3 (int8 MAPE 27.0147% > v1 26.6049%) recompute exactly and
correctly leave **C7 and C8 FAIL**. Paper §H/§I numbers all appear in
correct context, with the two §H provenance flags above.

---

## Round-5 verification (final, scoped) — independent subagent

**Scope:** items 1–5 below only, read-only recomputation/grep/git;
no benchmarks run (no `qa_check.py` needed); nothing pushed. HEAD at
verification: `bf0ee79fea778e6293912780bab4b140f8010f54`
("C2 evidence artifacts: profile probe + ample reps5 ratio 0.999
(tokens identical)") on `research/v1.1-improvements`.

| # | Item | Verdict |
|---|---|---|
| 1 | `c2fix_ample` medians/ratio + token-flag consistency | **PASS** (medians/ratio exact; token equality not recomputable from this JSON alone — see below) |
| 2 | `probe_c2_profile` timers | **PASS** |
| 3 | Frozen tag + `benchmarks/results/` diff | **PASS** |
| 4 | Docs consistency (0.999x / no remaining 1.020) | **PASS** |
| 5 | `git ls-remote origin` vs local heads | **PASS** |

### R5-1. `benchmarks/results/c2fix_ample_20261213_123634.json` — PASS

Recomputed with `statistics.median` from stored `walls_s` (n=5/arm):

- ram_only walls sorted: `[8.701893958030269, 9.023994529969059,
  9.19577951298561, 9.733642805949785, 10.145286454004236]` →
  median **9.19577951298561** (9.1958), exactly equal to stored
  `medians_s.ram_only` ✓.
- adaptive walls sorted: `[8.862600784981623, 9.184513960033655,
  9.189083245000802, 9.234880531090312, 9.819645881070755]` →
  median **9.189083245000802** (9.1891), exactly equal to stored
  `medians_s.adaptive` ✓.
- Ratio recomputed: `9.189083245000802 / 9.19577951298561 =
  0.9992718107284596` (0.9993), exactly equal to stored
  `ratio_adaptive_over_ram` ✓. Claimed 9.1958 / 9.1891 / 0.9993
  all reproduce.
- `first_rep_tokens_identical`: stored flag is `true` and no field
  in the JSON contradicts it (keys are only `walls_s`,
  `medians_s`, `ratio_adaptive_over_ram`,
  `first_rep_tokens_identical`, `note`). **Token equality cannot
  be recomputed from this JSON alone** — it stores no token
  arrays, only the boolean flag; the flag is therefore accepted
  as stored, not independently verified, from this file.

### R5-2. `benchmarks/results/probe_c2_profile_20261213_123451.json` — PASS

- ram_only timers_s: snapshot/place/materialize/meta = **0.0 / 0.0 /
  0.0 / 0.0** exactly.
- adaptive timers_s: snapshot **0.04665882280096412**,
  place **0.05097285285592079** (sum 0.09763167565688491 s — small,
  ~1% of its 9.577044571982697 s wall), materialize
  **0.0033368620788678527** → 0.00 at 2 d.p., meta
  **0.003056558663956821** → 0.00 at 2 d.p. ✓ (claimed ~0.00
  materialize/meta vs ram_only 0.00 confirmed).
- Both arms store identical `generated_first8` =
  `[81, 280, 98, 90, 216, 89, 254, 84]` (probe-local token check).

### R5-3. Frozen integrity — PASS

- `git rev-parse 'mosaic-v1.0^{commit}'` →
  `144094beb72e4b574829a01dfb143e0a4b8b8671` — exactly the required
  hash ✓ (annotated tag object `5a74503c2a58cad87b04f43be75f107d3d7e4667`).
- `git diff mosaic-v1.0 HEAD --stat -- benchmarks/results/`:
  **25 files changed, 1783 insertions(+), 0 deletions**;
  `--name-status` shows **25 paths, all `A` (added), 0 `M`, 0 `D`** —
  including the two new artifacts
  `c2fix_ample_20261213_123634.json` and
  `probe_c2_profile_20261213_123451.json`. **No modified v1.0 files;
  no FAIL paths.**

### R5-4. Docs consistency (C2 ample ratio) — PASS

Grep for `0.999|1.020|c2fix` in all three files; all now cite
**0.999x** with the `c2fix_ample_20261213_123634.json` artifact:

- `research/PAPER_DRAFT_V1_1.md:408` (§H): "Re-measured ample ratio
  (same protocol, reps 5 randomized, rounds artifact
  c2fix_ample_20261213_123634.json): 0.999x (medians 9.189 vs
  9.196 s, first-rep tokens identical); overhead profile
  probe_c2_profile_20261213_123451.json (meta 0.82s -> 0.00s)."
- `research/V1_1_RESEARCH_IMPROVEMENTS.md:47`: "Re-measured ample
  ratio (reps5 randomized, same protocol; artifact
  c2fix_ample_20261213_123634.json): **0.999x PASS** (medians
  9.189 vs 9.196 s)".
- `research/STATISTICAL_VALIDATION.md:22`: "V1.1 driver
  (demoted-set cache, commit 38ada86) re-measures **0.999x
  (c2fix_ample_20261213_123634.json) PASS** (reps5 randomized,
  same protocol)".

**Remaining 1.020 claim: none.** `grep -n '1\.020'` across all
three files returns no matches. (Historical v1.0 1.233x FAIL is
preserved alongside, correctly labelled as v1.0-driver, in all
three contexts.)

### R5-5. Remote vs local (`git ls-remote origin`) — PASS

Remote (`git ls-remote origin`):

```
1406f9a2c0b885908db85cf6e17e22ac041c6b59  HEAD
1406f9a2c0b885908db85cf6e17e22ac041c6b59  refs/heads/main
bf0ee79fea778e6293912780bab4b140f8010f54  refs/heads/research/v1.1-improvements
ad31fef111ac9cd61bb2d22302aab1516331ef58  refs/pull/1/head
5a74503c2a58cad87b04f43be75f107d3d7e4667  refs/tags/mosaic-v1.0
144094beb72e4b574829a01dfb143e0a4b8b8671  refs/tags/mosaic-v1.0^{}
```

Local heads (`git for-each-ref refs/heads refs/tags`): `main` =
`1406f9a2c0b885908db85cf6e17e22ac041c6b59`, `research/v1.1-improvements`
= `bf0ee79fea778e6293912780bab4b140f8010f54`, tag object =
`5a74503c2a58cad87b04f43be75f107d3d7e4667`.

- Remote branch `research/v1.1-improvements`
  (`bf0ee79fea778e6293912780bab4b140f8010f54`) **equals local HEAD
  exactly** ✓; remote `main` and tag refs also match local heads.

### R5 overall

**PASS (scoped).** The C2 ample claim now has a stored 5-rep
artifact whose medians (9.1958 / 9.1891) and ratio (0.9992718107 →
0.9993) recompute exactly; the probe shows materialize/meta at
0.0033/0.0031 s (~0.00) vs ram_only 0.00 with snapshot+place
0.0976 s; frozen tag `144094b…` is exact with results-diff
additions-only (25 A / 0 M / 0 D); all three docs cite 0.999x with
the c2fix artifact and no 1.020 remains; remote
`research/v1.1-improvements` = local HEAD `bf0ee79…`. Sole stated
limitation: `first_rep_tokens_identical=true` in the c2fix JSON is
a stored flag with no token arrays in that file, so token equality
is not independently recomputable from that artifact alone (the
separate probe artifact does store identical first-8 tokens).

---

## Round-6 verification (ultimate) — independent subagent

**Scope:** only the ultimate additions on branch
`research/ultimate-completion` at HEAD
`f2af6fd9dd6ce407b77c3cc7c66b4763deb55ef3` (ultimate range
`4813eed..HEAD` = `53d12a0` + `f2af6fd`), verified from raw
files/execution; no main-agent claim taken on trust. Allowed
executions only: `orchestrator.py validate/list/dry-run`,
`smoke_adapter.py`, `./build/mosaic_tests`, `qa_check.py`. No other
benchmarks run; nothing pushed by this audit. The smoke script's
timestamped output JSON and `qa_check.py`'s overwrite of
`FIGURE_QA_REPORT.md` (which truncates the manual ultimate note)
were removed/restored (`git checkout`) so this append is the only
modification.

| # | Item | Verdict |
|---|---|---|
| 1 | Frozen integrity + repo PRIVATE | **PASS** |
| 2 | Orchestrator commands / frozen-guard logic | **PARTIAL** — validate/list/dry-run **PASS**; frozen-overwrite guard **FAIL** as claimed |
| 3 | Adapter + stats smoke / tests / `capi.cpp` diff | **PASS** (with numpy-interpreter caveat, §3) |
| 4 | Figures fig10–12 + 5 arch FAILs | **PARTIAL** — headline numbers PASS; fig12 manifest has empty `sources`; QA note misattributes arch FAIL cause |
| 5 | Explorer numbers / hard-coding | **PARTIAL** — most numbers match; bootstrap CI display broken; several hard-coded result values |
| 6 | 1.7B subset | **PARTIAL** — tokens/peak/walls PASS; static_ssd `0` caveat honest in substance, mechanism misdescribed |
| 7 | Remote state | **PASS** |

### R6-1. Frozen integrity — PASS

- `git rev-parse 'mosaic-v1.0^{commit}'` →
  `144094beb72e4b574829a01dfb143e0a4b8b8671` (required hash exact;
  annotated tag object `5a74503c2a58cad87b04f43be75f107d3d7e4667`).
- `git diff --name-status mosaic-v1.0 HEAD -- benchmarks/results/`:
  **27 paths, all `A`, 0 `M`, 0 `D`** — no FAIL paths. Ultimate-only
  (`4813eed..HEAD`): 2 additions (`exp_17b_subset_20261213_125006.json`,
  `exp_17b_subset_run.log`).
  `research/V1_RELEASE_CHECKSUMS.txt` diff vs tag is 0 bytes.
- `gh repo view --json visibility,nameWithOwner` →
  `{"isPrivate":true,"nameWithOwner":"YuvrajSinghBhadoria2/mosaic",
  "visibility":"PRIVATE"}` — **PRIVATE confirmed**.

### R6-2. Orchestrator — PARTIAL (commands PASS, guard FAIL)

Executions (all exit 0):

```
$ python3 benchmarks/orchestrator.py validate
VALIDATE: PASS — frozen tag intact, results add-only, manifests verify
$ python3 benchmarks/orchestrator.py list        # baseline/c4probe/c2profile/c2ample/17bsubset/17bprobe; suites probes, subset, all-cheap
$ python3 benchmarks/orchestrator.py dry-run probes   # baseline + c4probe + c2profile; resources: OK (disk_free_gib 47)
```

Frozen-guard inspection (`benchmarks/orchestrator.py`): the guard
does **not** do what the docstring/dry-run claim ("refuses to
overwrite any artifact recorded in the frozen v1.0 release
manifest", `frozen artifacts are never overwritten (checked
pre/post run)`, ll. 6, 188):

- `run_one` (ll. 81–115) snapshots only result **filenames**
  before/after (`before`/`after` sets, ll. 86, 104) and runs the
  subprocess unconditionally (`subprocess.run`, l. 101) — there is
  no pre-run refusal. A violation is recorded only if a **new**
  filename (`after - before`, l. 105) is in the frozen set
  (ll. 106–109). An in-place overwrite of an existing frozen file
  (the normal overwrite case) produces no new filename and is
  therefore **not detected**; no pre/post hashes of existing
  files are compared in `run_one`. (`frozen_paths()`, ll. 48–56,
  does parse `V1_RELEASE_CHECKSUMS.txt` — 180 paths, 162 under
  `benchmarks/results/` — but the set is only consulted as above.)
- `validate()` (ll. 118–145) never reads
  `V1_RELEASE_CHECKSUMS.txt`: it checks the tag commit, a git
  `M`/`D` diff over `benchmarks/results/`, JSON parseability, and
  orchestrator-manifest checksums (ll. 135–140). That git-diff
  leg does catch tracked modifications/deletions after the fact,
  which is why validate PASSes today, but it is not a
  checksum-based pre/post guard and cannot *refuse* an overwrite.

**Verdict: commands PASS; "refuses/reports overwrites" claim FAIL.**
Fix would be: hash frozen files before the run, refuse if any
target path is frozen, and re-hash after (or simply make `run`
call `validate()`-equivalent hash checks pre/post).

### R6-3. Adapter + stats — PASS (interpreter caveat)

- `./build/mosaic_tests` → **70 passed, 0 failed**, exit 0.
- Smoke: with the shell-default `python3` (ruffenv shim, no numpy)
  the literal command fails at import
  (`python/mosaic_driver.py:30` `ModuleNotFoundError: numpy`).
  With `PATH=/usr/local/bin:$PATH python3 benchmarks/smoke_adapter.py`
  (Python 3.13.7, numpy 2.2.6) → **SMOKE PASS**, exit 0:
  `adapter_tokens_match_ref=true`, ref = adapter =
  `[98, 105, 30, 216, 68, 88, 6643, 216]`; all stats fields present
  (`ram_utilization`, `tier_ram/comp/ssd/drop_bytes`, `decisions`,
  `" decisions"` — each `true`); `stats_sane=true`;
  `llamacpp_stub_refuses=true` (`LlamaCppBackend.__init__` raises
  `NotImplementedError`, `python/backend_adapter.py:131`);
  `kv_dim=192`, `n_layers=30`.
- `src/capi.cpp` diff: ultimate-only (`4813eed..HEAD`) is exactly
  additive stats fields — buffer `2048→3072`, new
  `"decisions"` alias alongside the retained `" decisions"`,
  `"ram_utilization"`, `"tier_{ram,comp,ssd,drop}_bytes"` fed from
  the pre-existing `by_tier[]` sums. Vs tag `mosaic-v1.0` the diff
  additionally contains the pre-ultimate C4 fields
  (`decision_p50/p95/mean_s`, already present at `4813eed`) —
  still additive only. No C-ABI signature change, no
  `include/` diff, retained legacy fields unchanged: **no protocol
  change**. `libmosaic.dylib` is gitignored (`.gitignore:5`
  `*.dylib`, untracked) — the smoke result depends on the locally
  built dylib, as expected.

### R6-4. Figures fig10–12 — PARTIAL (numbers PASS, provenance/note flaws)

Headline recomputations from stored data:

- **fig10** (`workload_shift_v2_20261212_170718.csv`, n=5/policy,
  groupby median): adaptive makespan **6.931196 s → label 6.9s ✓**;
  static_recompute **40.531563 s → 40.5s ✓** (also static_ssd
  7.085355 s / 90.805 MB, adaptive 48.590 MB SSD written — matches
  script `fig10_pareto.py:27` and the SVG text labels).
- **fig11** (`exp_j_20261212_180745.json`): int8 MAPE recomputed
  from `heldout_cells` pred/actual = **26.604933%** = stored
  `metrics.int8.MAPE_pct` (26.6049…) → **26.6% ✓**. Stored
  `C8_thresholds` = `"MAPE recompute<=20 ssd<=25 decomp<=20; bias
  ±10%; agreement>=80% (design §1.2)"` verbatim (script asserts
  substrings, `fig11_residuals.py:19`; panel B draws a single
  20% line, so the ssd≤25 leg is text-only).
- **fig12** (`analysis_c9_c8v2.json` `C9.per_rep`, n=5): medians
  lossless **2.995501 → 3.00s ✓**, adaptive **3.333984 → 3.33s ✓**,
  any **1.548104 → 1.55s ✓** (ratios 1.113 / 2.154; SVG reads
  1.11x/2.15x). `probe_c4_20261213_122726.json`: p95
  **0.00044 s = 0.44 ms ✓**, frac 0.0606% → SVG 0.061%,
  10.356 µs → 10.4 µs/decision ✓.
- Manifests exist for all three and `qa_check.py` rerun reports
  **PASS (all checks True) for fig10/fig11/fig12**, 13/18 overall.
  Caveat: fig12's manifest `sources` is **`[]`** — its source-hash
  check passes vacuously; provenance rests on the
  `data_availability` string, not hashed sources (fig10: 3 hashed
  sources ✓; fig11: 1 ✓).
- **5 arch FAILs:** pre-existing w.r.t. ultimate — ultimate diff
  (`4813eed..HEAD`) touches `research/figures/final/` only with
  fig10–12 additions (9 files) and `research/figures/architecture/`
  not at all. (Literal `mosaic-v1.0..HEAD` final/ diff also shows
  fig08 `M` and fig09 `A`, both pre-ultimate v1.1 changes.) But the
  committed QA note's cause is **wrong**: the rerun shows
  `png_width_ge_2000/png_height_ge_800 = True` for all five; the
  failing check is `sources_hash_match=False`, from
  `src/capi.cpp` (manifest `95488a1b…` vs actual `4178ef22…`) and
  `python/mosaic_driver.py` (`b1585cb6…` vs `299da7e6…`) — both
  already modified vs v1.0 before ultimate, neither touched by
  fig10–12. The note's "PNG-dimension failures; arch PNG re-export
  is the follow-up" remedy therefore does not address the actual
  (source-drift) failure, though the FAILs themselves are honestly
  reported in the table.

### R6-5. Explorer — PARTIAL

Displayed numbers vs artifacts (`research/explorer/index.html`):

- C2 ratio **0.999x ✓** (0.9992718107 formatted .3f, `c2fix_ample…`);
  selective **249/256** (Konly80) and 248/256 (err20) ✓;
  int8 MAPE **26.6% ✓** (26.6049…); 1.7B walls **83.7s / 114.5s ✓**
  (83.748 / 114.486, plus ram_only 77.2s); H v2 medians generated
  from CSV ✓. The builder (`build_explorer.py:12–41,65–79`) does
  read the result files and embeds sha256 prefixes.
- **Bootstrap CI: FAIL.** Evidence row C1 displays
  `ratio None (bootstrap {})`: the builder looks for top-level
  `ratio_ci`/`ci` and `median_ratio_vs_ssd`/`ratio_of_medians_vs_ssd`
  keys (`build_explorer.py:40–44`) that do not exist in
  `bootstrap_c1.json`, whose actual v2-vs-SSD values are nested at
  `v2.comparisons.static_ssd`: median ratio-of-medians
  **0.8036493685**, paired 95% CI **[0.6457136164, 0.9517630279]**,
  unpaired [0.5498948916, 0.9517630279]. So the page's claim that
  the CI is in Evidence is not fulfilled by the generated HTML.
- **Hard-coded result values** in `build_explorer.py` (beyond
  criteria thresholds/labels): C6 evidence `logit diff 0.0` (l. 49);
  C10 evidence `0.753x N=2 tight` (l. 53); `54–190× costlier than
  SSD at ≤2048 tok` (l. 122); `1.233× FAIL` v1.0 driver (l. 160);
  `70 unit checks` (l. 165); hardware/OS strings `i7-9750H 6C/12T,
  16 GiB … macOS 26.7.3` (ll. 170–171); verdict strings themselves
  are hard-coded (ll. 44–53). Also the C9 label `Within 1.25x of
  oracle` (l. 52) contradicts the design threshold ≤1.15×
  (`research/EXPERIMENT_DESIGN.md:93`); the actual 1.113 ratio
  passes either way.

### R6-6. 1.7B subset — PARTIAL

`exp_17b_subset_20261213_125006.json`: `tokens_match_ram` =
`{ram_only: true, static_ssd: true, adaptive: true}` — **all true ✓**
(first-8 `[6511, 98, 98, 40275, 6643, 84, 216, 96]` identical in all
arms). Walls: ram_only 77.155 s, static_ssd **114.486 s**, adaptive
**83.748 s** (adaptive/SSD = 0.7315). Adaptive accounted peak
**74448896** vs required **213909504** = **0.348039 (34.80%)**, under
the 35% cap (74868326 B) ✓.

`static_ssd` peak `0`: the driver *does* sample every step —
`accounted.append(mosaic_ram_used)` unconditionally at
`python/mosaic_driver.py:471` — but for `static_ssd` each completed
block is snapshotted then moved to SSD inside `place_block`
(ll. 385–400) before that step's sample (placement at ll. 466–470
precedes the sample), so post-placement RAM samples are
structurally 0 and the transient snapshot RAM is never sampled;
`ram_only` likewise never calls `place_block` (ll. 466) and also
records 0. `research/FINAL_BENCHMARK_REPORT.md:20–21` ("0 = not
recorded, not zero") and the explorer ("not recorded on static
path") warn correctly **in substance** — 0 must not be read as a
measured peak — but "not sampled/not recorded" misdescribes the
mechanism (sampled every step, always post-move). Hence PARTIAL on
the honesty wording, PASS on all numbers.

### R6-7. Remote — PASS

`git ls-remote origin`:

```
1406f9a2c0b885908db85cf6e17e22ac041c6b59  HEAD / refs/heads/main
f2af6fd9dd6ce407b77c3cc7c66b4763deb55ef3  refs/heads/research/ultimate-completion
4813eed6951f4d404ad275f5850f3e2daab5c5b0  refs/heads/research/v1.1-improvements
ad31fef111ac9cd61bb2d22302aab1516331ef58  refs/pull/1/head
5a74503c2a58cad87b04f43be75f107d3d7e4667  refs/tags/mosaic-v1.0
144094beb72e4b574829a01dfb143e0a4b8b8671  refs/tags/mosaic-v1.0^{}
```

Remote `research/ultimate-completion` (`f2af6fd…`) **equals local
HEAD exactly** (pushed before this audit; this audit pushed
nothing); remote `main`, `research/v1.1-improvements`, and tag refs
match local heads. Repo visibility **PRIVATE** (§R6-1).

### R6 overall

**PARTIAL.** The ultimate additions' quantitative core verifies:
frozen tag/results intact (27 A / 0 M / 0 D), orchestrator
validate/list/dry-run execute clean, adapter smoke passes with
token-identical output and honest llama.cpp refusal, `capi.cpp`
ultimate diff is additive-only stats fields, fig10/11/12 headline
numbers recompute exactly (6.931196→6.9s, 40.531563→40.5s, int8
MAPE 26.604933%, oracle medians 3.00/3.33/1.55 s, C4 p95 0.44 ms),
explorer's main displayed numbers match artifacts, and the 1.7B
subset shows tokens matching with adaptive peak 74448896 =
34.80% of required under the 35% cap. The defects are in the
guarantee/documentation layer, not the data: (i) the orchestrator
frozen-guard cannot refuse or detect in-place overwrites of frozen
files as claimed; (ii) fig12's manifest lists no sources (vacuous
QA pass) and the QA note attributes the 5 pre-existing arch FAILs
to PNG dimensions when the actual failing check is source-hash
drift in `capi.cpp`/`mosaic_driver.py`; (iii) the explorer's
bootstrap-CI evidence renders `ratio None (bootstrap {})` against
a real artifact CI of [0.646, 0.952], and several result values
(0.0 logit diff, 0.753x, 54–190×, 1.233×, 70 checks) are
hard-coded; (iv) the static_ssd `0` caveat is honest in substance
but misdescribes post-placement sampling as "not sampled". None of
these overturns a stored number; all four should be fixed before
the ultimate branch is described as fully verified.

---

## Round-7 verification (scoped re-verification of round-6 defects) — independent subagent

**Scope:** only the six round-6 defects below, on branch
`research/ultimate-completion` at local HEAD
`c4a99de1138bc1c5f6dfb08506097bfe400adefd`, verified from raw
files/execution; no main-agent claim taken on trust. Allowed
executions only: `orchestrator.py validate`, `qa_check.py`, explorer
grep/read, git/`gh` read-only commands. No benchmarks run; nothing
pushed; no files modified by this audit except this append
(`qa_check.py`'s overwrite of `FIGURE_QA_REPORT.md` was restored
with `git checkout`, as in round 6, leaving the tree clean apart
from this append). The append itself is uncommitted by design, so
local HEAD remains `c4a99de…` at verification time.

| # | Item | Verdict |
|---|---|---|
| 1 | Orchestrator frozen-hash guard in `run_one` + checksum `validate()` | **PASS** (detection, not pre-run refusal — see caveat) |
| 2 | fig12 manifest sources non-empty + hashes match disk | **PASS** |
| 3 | Explorer ratio/CI, C9 label, hard-coded footnote, `static_ssd` wording | **PASS** |
| 4 | QA-report cause correction + `qa_check.py` rerun | **PASS** |
| 5 | Frozen integrity unchanged + repo PRIVATE | **PASS** |
| 6 | Remote ultimate vs local HEAD | **PASS** |

### R7-1. Orchestrator guard + validate — PASS

`python3 benchmarks/orchestrator.py validate` (exit 0):

```
info: 3 code files drifted vs v1.0 manifest (expected across versions)
VALIDATE: PASS — frozen tag intact, results add-only, manifests verify
```

exactly as required. Independent recomputation of every
`V1_RELEASE_CHECKSUMS.txt` entry confirms the partition behind that
line: **0 evidence mismatches** (all `benchmarks/results/*` +
`research/PAPER_DRAFT*` entries present and matching) and exactly
**3 code drifts**: `src/capi.cpp`, `python/mosaic_driver.py`,
`tests/test_main.cpp`.

Code trace (`benchmarks/orchestrator.py`):

- `validate()` (ll. 141–153) now reads `V1_RELEASE_CHECKSUMS.txt`,
  recomputes SHA-256 per entry, appends evidence mismatches
  (`benchmarks/results/` or `research/PAPER_DRAFT…`) to `problems`
  and non-evidence mismatches to `code_drift`, which is printed as
  `info: … code files drifted` (l. 153) and never affects the
  PASS/FAIL verdict (ll. 165–169). The tag check (ll. 128–131) and
  the git `M`/`D` add-only leg over `benchmarks/results/`
  (ll. 132–137) are retained.
- `run_one()` (ll. 81–123) builds `frozen_hashes` **before** the
  subprocess: `{rel: sha256(ROOT/rel) for rel in frozen_paths()
  if rel.startswith("benchmarks/results/") and (ROOT/rel).is_file()}`
  (ll. 90–91), where the subprocess runs at l. 105. **After** the
  run it recomputes **every** pre-existing frozen evidence file
  (ll. 114–117): `if not pp.is_file() or sha256(pp) != h` appends
  `MODIFIED/DELETED frozen artifact: <rel>` to `violations`, and
  `status` becomes `failed` whenever `violations` is present
  (l. 120). The old new-filename check (ll. 108–113) is retained
  in addition. **Hypothetical in-place overwrite trace (no file
  was actually overwritten):** overwriting an existing frozen
  results file in place produces no new filename, but its path is
  in `frozen_hashes` with the pre-run hash `h`; post-run
  `sha256(pp) != h`, so a violation is recorded and the run is
  marked failed — the round-6 blind spot is closed. Deletion is
  caught by the `not pp.is_file()` arm.
- **Caveat (does not change the verdict against the stated
  criterion):** the guard *detects* post-hoc; it does not refuse
  pre-run — the subprocess (l. 105) executes before the comparison
  (ll. 114–117), so a violating experiment could damage a file and
  only then be flagged `failed`. `run_one` also hashes only frozen
  files that exist at start and only under `benchmarks/results/`
  (the frozen paper is covered by `validate()`, not `run_one`),
  and `validate()`'s checksum loop silently skips missing files
  (`if pp.is_file() and …`, l. 149), relying on the git-diff leg
  for deletions. No evidence file is currently missing or
  mismatched, so validate PASSes legitimately today.

### R7-2. fig12 manifest — PASS

`research/figures/manifests/fig12_oracle_overhead_manifest.json`
`sources` is now non-empty (2 entries; round 6 found `[]`).
Recomputed SHA-256 vs disk:

| Path | Manifest sha256 | Recomputed | Match | Bytes |
|---|---|---|---|---|
| `benchmarks/results/analysis_c9_c8v2.json` | `2a446cef…4303c6` | `2a446cefb2937d26517f89b590d189325d8337b532db35002aab9a457b4303c6` | ✓ | 3669 = 3669 ✓ |
| `benchmarks/results/probe_c4_20261213_122726.json` | `566856b4…b8748` | `566856b43f82ef1969117825299bb105eca72e5cc33ae1283348cdf5db5b8748` | ✓ | 314 = 314 ✓ |

Both required paths present with both hash and byte count matching
the files on disk (also confirmed by `shasum -a 256`). The fig12
QA pass is no longer vacuous.

### R7-3. Explorer — PASS

In `research/explorer/index.html` (line 78, C1 row): **"ratio 0.804
(bootstrap (0.646, 0.952))"** — present exactly once; `"None"`,
`"{}"` and `"ratio None"` occur **0 times** in the generated HTML.
These are the correct roundings of the stored artifact
`bootstrap_c1.json` `v2.comparisons.static_ssd`:
`median_ratio_of_medians = 0.8036493685 → 0.804`,
`bootstrap_paired_95ci = [0.6457136164, 0.9517630279] → (0.646,
0.952)`. Builder confirmation:
`research/explorer/build_explorer.py:40`
`_ssd = boot["v2"]["comparisons"]["static_ssd"]`, l. 41
`ci = tuple(round(x,3) for x in _ssd["bootstrap_paired_95ci"])`,
l. 42 `ratio_ssd = round(_ssd["median_ratio_of_medians"], 3)`,
rendered at l. 45.

- **C9 label:** "Within 1.15x of oracle (design §5.3)" — builder
  l. 53 and index.html C9 row (§R7-3 grep: `Within 1.15x` ×1),
  replacing the round-6 "1.25x" contradiction.
- **Hard-coded footnote:** index.html ll. 79–83 (builder ll.
  160–164): "Reference values quoted from audited text (not
  regenerated here): C10 0.753x, v1.0-driver C2 1.233x, recompute
  54–190x, C6 logit diff 0.0, 70 unit checks — see
  `research/STATISTICAL_VALIDATION.md`." All five round-6
  hard-coded values are now explicitly listed as quoted references.
- **`static_ssd` peak wording:** index.html l. 64 (builder l.
  145): "sampled post-move (~0 by construction; not a budget
  measure)" — correctly describes the post-placement sampling
  mechanism identified in round 6.

### R7-4. QA cause + rerun — PASS

`research/figures/FIGURE_QA_REPORT.md` ll. 34–38 now contain the
correction: "The 5 arch/fig01 FAILs are `sources_hash_match=False`
(manifest source hashes predate later code edits to
capi.cpp/mosaic_driver.py), NOT PNG dimensions … Corrects the note
above." (The original ultimate-run note at ll. 26–32 is preserved
above the correction, explicitly superseded.)

Rerun (`research/figures/scripts/qa_check.py`; the shell-default
`python3` shim lacks matplotlib, so as in round 6 it was run with
`PATH=/usr/local/bin:$PATH python3 …`, exit 0):

- **fig10_pareto, fig11_residuals, fig12_oracle_overhead: PASS**,
  every check `True` (exports, PDF/SVG headers, PNG dims,
  `sources_hash_match`, `script_hash_match`).
- **Overall 13/18 PASS** — exactly as required.
- The 5 FAILs (`arch_controller`, `arch_lifecycle`,
  `arch_pipeline`, `arch_system`, `fig01_architecture`) each show
  `png_width_ge_2000=True, png_height_ge_800=True` with
  `sources_hash_match=False` as the sole failing check —
  independently corroborating the correction's cause.
  `FIGURE_QA_REPORT.md` was then restored (`git checkout`) so the
  committed correction text remains in the tree.

### R7-5. Frozen integrity + PRIVATE — PASS

- `git rev-parse 'mosaic-v1.0^{commit}'` →
  `144094beb72e4b574829a01dfb143e0a4b8b8671` — exact required hash.
- `git diff --name-status mosaic-v1.0 HEAD -- benchmarks/results/`:
  **27 paths, all `A` (added), 0 `M`, 0 `D`** — results diff vs tag
  remains add-only, unchanged in kind since round 6.
- `gh repo view --json visibility,nameWithOwner,isPrivate` →
  `{"isPrivate":true,"nameWithOwner":"YuvrajSinghBhadoria2/mosaic","visibility":"PRIVATE"}`
  — **PRIVATE confirmed**.

### R7-6. Remote — PASS

Local HEAD (`research/ultimate-completion`):
`c4a99de1138bc1c5f6dfb08506097bfe400adefd`.
`git ls-remote origin`:

```
1406f9a2c0b885908db85cf6e17e22ac041c6b59  HEAD / refs/heads/main
c4a99de1138bc1c5f6dfb08506097bfe400adefd  refs/heads/research/ultimate-completion
4813eed6951f4d404ad275f5850f3e2daab5c5b0  refs/heads/research/v1.1-improvements
ad31fef111ac9cd61bb2d22302aab1516331ef58  refs/pull/1/head
5a74503c2a58cad87b04f43be75f107d3d7e4667  refs/tags/mosaic-v1.0
144094beb72e4b574829a01dfb143e0a4b8b8671  refs/tags/mosaic-v1.0^{}
```

Remote `research/ultimate-completion` (`c4a99de…`) **equals local
HEAD exactly** at verification time. This audit made no commit and
no push: the present append is uncommitted, so once the parent
session commits it, local will be one commit ahead of remote until
pushed — reported here so that expected divergence is not mistaken
for a pre-existing mismatch.

### R7 overall

**PASS (scoped).** All six round-6 defects are fixed as specified:
(i) `run_one` now hashes every pre-existing frozen evidence file
before the subprocess and compares after, so an in-place overwrite
or deletion of a frozen file — invisible to the old filename-set
guard — is traced to an explicit `MODIFIED/DELETED frozen artifact`
violation and a `failed` status (detection after the run, not
pre-run refusal); `validate()` verifies the frozen evidence
checksums from `V1_RELEASE_CHECKSUMS.txt`, passes, and reports the
exactly-three code drifts (`capi.cpp`, `mosaic_driver.py`,
`test_main.cpp`) as info only. (ii) fig12's manifest lists both
required sources with SHA-256s and byte counts recomputed
byte-for-byte against disk. (iii) The explorer renders ratio
0.804 with bootstrap CI (0.646, 0.952) from
`boot["v2"]["comparisons"]["static_ssd"]` (no `None`/`{}` in the
HTML), labels C9 "Within 1.15x", footnotes all hard-coded reference
values as quoted-not-regenerated, and words the `static_ssd` peak
"sampled post-move". (iv) `FIGURE_QA_REPORT.md` carries the
`sources_hash_match=False` correction, and the `qa_check.py`
rerun confirms fig10/11/12 PASS and 13/18 overall with PNG dims
True on all five arch FAILs. (v) Frozen tag `144094b…` exact,
results diff 27 A / 0 M / 0 D, repo PRIVATE. (vi) Remote ultimate
equals local HEAD `c4a99de…`. Residual caveats are minor and
previously-noted in kind: detection is post-hoc rather than
pre-run refusal, `validate()` skips missing files in its checksum
loop (none missing today), and `qa_check.py` needs the
non-shim interpreter for matplotlib.

---

## Round-8 verification (V2)

Independent skeptical audit, branch `research/mosaic-v2`, local HEAD
`40b68682bb8bb0e06a18f2e1a3c4564799401806`. Verified from raw files /
execution only; main-agent claims not trusted. Demo and sweep were
NOT rerun (long); their stored artifacts were verified instead.
Allowed executions used: `git`, `gh run view`, `benchmarks/orchestrator.py
validate`, `build/mosaic_tests`, `research/figures/scripts/qa_check.py`
(with `/usr/local/Caskroom/miniconda/base/bin/python`; system `python3`
lacks matplotlib, as in round 7).

### R8-1. Patch fidelity — PASS

`research/llamacpp_kv_accessor.patch` (198 lines, 8642 bytes,
SHA-256 `9ad3551cecf19c35a39ad5a2b32165c1c6030ddddca67435c5b19b59f34ffa5f`)
is **byte-for-byte identical** to
`git -C ~/open-discovery/llama.cpp diff -- include/llama.h
src/llama-context.cpp src/llama-kv-cache.cpp src/llama-kv-cache.h
src/llama-memory.h` (same length 8642, same SHA-256 above). llama.cpp
tree HEAD is `76f186df71a41abb3ee20fffedee31ca5dbc7d9f`. The separate
pre-existing working-tree diff in
`ggml/src/ggml-metal/ggml-metal-context.m` is present in that tree but
is **not** in the stored patch (`ggml-metal` grep: 0 hits) and is
correctly excluded from the 5-file diff. Patch content confirmed:
F32-only + `kv_dim <= 0` rejection (`t->type != GGML_TYPE_F32`, patch
l.61); rank<=2 (`ne[2] != 1 || ne[3] != 1`, l.64); kv_dim-validated row
check (`ne[0] == kv_dim || ne[1] == kv_dim`, l.67); `seq_to_stream`
indexing in both directions
(`v_cells.at(seq_to_stream.at(seq_id))`, ll.115,150); default-false
virtuals on `llama_memory_i` returning `false` (ll.193–194).

### R8-2. Demo artifact — PASS

`benchmarks/results/demo_llamacpp_20261213_133601.json`: ref
`kv_dim=192, n_layers=30, prompt_len=256`. All arms
`n_match_ref == 24`, `first_diverge_idx == null`: ssd, adaptive, int8.
Adaptive `demoted_by_controller == 623`. `tier_counts_after_demote`
sums to 990 (= 30 layers × 33 blocks) in every arm: ssd `{2:990}`,
adaptive `{2:623, 0:367}`, int8 `{1:990}`. All phases present and
positive in all arms (`prefill_gen1_s`, `snapshot_s`, `demote_s`,
`evict_zero_s`, `restore_s`, `gen2_s`; e.g. adaptive
3.9505/0.0397/0.3338/0.0271/0.0583/0.2826 s). Code honesty confirmed:
`benchmarks/demo_llamacpp.py` ll.7–9 docstring labels eviction as
zeroing via `llama_kv_copy_in` (no per-block evict API; `seq_rm` would
destroy positions; "zeroing is the honest simulation, labelled"),
and l.97 comments "eviction simulation (zero every block in cache)";
zeroing is via `be.set_kv_block(l, b, Z, Z)` (ll.99–102).
`research/MOSAIC_V2_BACKEND_INTEGRATION.md` l.15 likewise says
"eviction-SIMULATED zeroing … labelled", and l.28 states llama.cpp
recompute replay is "NOT IMPLEMENTED in demo … not demonstrated —
do not claim".

### R8-3. Sweep artifact — PASS

`benchmarks/results/exp_llama_sweep_20261213_133749.json`: 3 models,
each `adaptive_tokens_match == true`, `adaptive_n_match == 24`:
`smollm2-135m-q8_0` (30 layers / kv_dim 192, unmanaged 3.9662 s,
demoted 623, tiers `{2:623, 0:367}` sum 990);
`smollm2-1.7b-q8_0` (24 / 2048, unmanaged 24.2465 s, demoted 498,
tiers `{0:294, 2:498}` sum 792 = 24×33);
`smollm2-1.7b-q4_0` (24 / 2048, unmanaged 14.5920 s, demoted 498,
tiers `{0:294, 2:498}` sum 792). kv_dim/n_layers plausible and as
specified (135M: 30/192; 1.7B: 24/2048).

### R8-4. CI evidence — PASS (scoped; run SHA predates docs/figs HEAD)

`gh run view 49085764671`: conclusion `success`, status `completed`,
single job `build-and-test` (id 150990715506) `success`, event `push`,
branch `research/mosaic-v2`, headSha
`36859697445b4602fe42b43ee3b0170729bbae0e`. Logs show
`136 passed, 0 failed` (mosaic_tests) and
`VALIDATE: PASS — frozen tag intact, results add-only, manifests verify`.
`.github/workflows/ci.yml` at that SHA is identical to the working
tree (`fetch-depth: 0`, l.19; `-DMOSAIC_BUILD_TORCHLESS=OFF`, l.23;
job runs build + unit tests + orchestrator validate only, no
benchmarks). Note: the run predates current HEAD `40b6868…`; the
intervening commits (`3685969..HEAD`, 34 files) touch only
`research/MOSAIC_V2_*.md` docs and `research/figures/` outputs — no
`src/`, `tests/`, or workflow changes. Local rerun at HEAD:
`orchestrator.py validate` → `VALIDATE: PASS` (exit 0, 7 code-file
drifts info-only); `./build/mosaic_tests` → `136 passed, 0 failed`.

### R8-5. Fig13 / QA — PASS

`research/figures/manifests/fig13_cross_model_manifest.json` sources
are non-empty (2 entries) and hashes recompute exactly against disk:
demo `a0618a2bd80e48399d5073e41d48f486756ccf3c6ab0c9374558a3db8273d21d`
(7134 bytes), sweep
`1fd922158a1b2f88a7d3ae2f51262e420545b35b9629164501615e39b3a879b0`
(2218 bytes); script hash `42171701…` also matches. `FIGURE_QA_REPORT.md`
shows 19 PASS rows / 0 FAIL; rerun of `qa_check.py` (conda python,
above) printed `PASS` for all 19 figures including `fig13_cross_model`
and wrote `19/19 PASS`, leaving the tracked report byte-unchanged
(`git status` clean for that file). Spot-check: fig13 script reads
`sweep["models"][...]["unmanaged_wall_s"]` directly and formats
`{:.1f}s`; for `smollm2-1.7b-q8_0` the artifact value 24.2465 s →
`24.2s`, which is present verbatim in
`research/figures/final/svg/fig13_cross_model.svg`. Match confirmed.

### R8-6. Frozen / private — PASS

`git rev-list -n1 mosaic-v1.0` and `git rev-parse
mosaic-v1.0^{commit}` both →
`144094beb72e4b574829a01dfb143e0a4b8b8671` (exact required hash).
`git diff --name-status 144094b… HEAD -- benchmarks/results/`: 29
paths, **all `A` (added), 0 `M`, 0 `D`** — results diff vs tag is
add-only. `gh repo view` → `visibility: PRIVATE`,
`YuvrajSinghBhadoria2/mosaic`. `git ls-remote origin`:
`research/mosaic-v2` = `40b68682bb8bb0e06a18f2e1a3c4564799401806`
**== local HEAD**; `research/ultimate-completion` =
`59c962d065bfdceac031e09de87e1e3a7b131634` == local
`research/ultimate-completion` branch.

### R8-7. Capability honesty — PASS (one shorthand noted)

Grep of `MOSAIC_V2_FINAL_COMPLETION_REPORT.md` +
`MOSAIC_V2_BACKEND_INTEGRATION.md`: no Linux-benchmark claim
(`PORTABILITY: PARTIAL — Linux build/tests PASS in CI; Linux
benchmarks + llama runtime on Linux NOT TESTED`, FINAL ll.16–17);
no llama-recompute claim (BACKEND l.28: `NOT IMPLEMENTED in demo …
do not claim`); no ARM claim (`ARM BLOCKED (no hardware)`, FINAL
l.17; corroborated by `MOSAIC_V2_PLATFORM_COMPATIBILITY.md`, ARM64
row NOT TESTED/BLOCKED). CI is scoped to build+tests via FINAL
l.16 ("Linux build/tests PASS in CI") alongside the run id at l.14;
the l.23 shorthand "CI green on Linux" is only interpretable under
that scope and is not a benchmark claim (ll.16–17 explicitly deny
Linux benchmarks). No overclaim found in the four probed categories.

### R8 overall

**PASS (scoped).** (1) Stored patch is byte-identical to the built
llama.cpp tree (SHA-256 `9ad3551c…`), ggml-metal diff correctly
excluded, all five required guards present. (2) Demo arms
ssd/adaptive/int8 all 24/24, diverge null, adaptive demoted 623,
tier sums 990, phases positive; eviction zeroing labelled simulation
in code and docs. (3) Sweep: 3 models, adaptive match true / 24 each,
135M 30/192, 1.7B 24/2048, demoted 498 with tier sum 792 on the 1.7B
models. (4) CI run 49085764671 success, `build-and-test`, log
136 passed + VALIDATE PASS, workflow matches (fetch-depth 0,
TORCHLESS=OFF); run SHA `3685969…` predates HEAD by docs/figs-only
commits, locally revalidated at HEAD (136/136, VALIDATE PASS).
(5) Fig13 manifest sources non-empty with hashes matching disk,
QA 19/19 on rerun, fig13 `24.2s` = 1.7B-Q8 unmanaged 24.2465 s in the
SVG. (6) Tag == `144094b…`, results add-only (29 A / 0 M / 0 D),
repo PRIVATE, remote `research/mosaic-v2` == local HEAD `40b6868…`
(ultimate `59c962d…` likewise). (7) No Linux-benchmark, llama-recompute,
or ARM overclaims; CI scoped to build+tests (l.23 shorthand noted).
No FAIL items. This append is uncommitted and unpushed; once the
parent session commits it, local will be ahead of remote by that
commit until pushed.

---

## Round-9 verification (reclamation)

Independent skeptical audit, branch
`research/mosaic-v2-runtime-reclamation`, local HEAD
`a830b8f85f1408aa7f611a0562768e7b3e74bf54`. Verified from raw files
only; main-agent claims not trusted. `exp_reclamation.py`,
`test_reclamation_faults.py`, and llama builds were NOT rerun.
Allowed executions used: `git`/`gh`, `benchmarks/orchestrator.py
validate`, `build/mosaic_tests`,
`research/figures/scripts/qa_check.py` (with
`/usr/local/bin/python3`; the shell-default `python3` shim lacks
matplotlib, as in rounds 6–8), and `python3 -c` JSON recomputation.
Only this file modified (the `qa_check.py` rerun regenerates
`FIGURE_QA_REPORT.md` byte-identically; `git status` confirms no
net change there). Not pushed.

### R9-1. Patch fidelity — PASS

Stored `research/llamacpp_kv_accessor.patch`: 19883 bytes, 459 lines,
SHA-256 `47e1da0b63310443945989d9c68ed7abfb716f08e8d2c8d2f05b99081588c691`.
`git -C ~/open-discovery/llama.cpp diff -- include/llama.h
src/llama-context.cpp src/llama-kv-cache.cpp src/llama-kv-cache.h
src/llama-memory.h`: 19883 bytes, same SHA-256 above —
**byte-identical** (llama.cpp HEAD `76f186df71a41abb3ee20fffedee31ca5dbc7d9f`;
the tree's separate `ggml-metal-context.m` diff is excluded by the
5-file pathspec and absent from the patch). Content confirmed in
the patch: mmap buft `CPU_MOSAIC_MMAP` (l.123; `mmap`
`MAP_PRIVATE|ANONYMOUS` page-rounded alloc, `buffer->buft = buft`,
custom free that refills holes then `munmap`s); hole registry
`g_mosaic_holes` map base→holes + mutex (ll.90–91, push/overlap-check
ll.396–411); `llama_kv_reclaim` (ll.21,50) with dim0 requirement
`(int32_t) tk0->ne[0] != kv_dim || tv0…` (l.358), F32 via
`mosaic_kv_row_of` (`t->type != GGML_TYPE_F32`, l.216), buft identity
`tk0->buffer->buft != mosaic_mmap_buffer_type()` (both tensors), and
page-round-**inward** (`start_r = mosaic_round_up(lo, ps)`,
`end_r = hi & ~(ps - 1)`, ll.388–389, skip if `end_r <= start_r`);
`mosaic_ensure_mapped` (l.161) called for K and V in `copy_in`
(ll.328,331) before writing restored data; env substitution
`MOSAIC_KV_MMAP` (l.197) sits **after** the offload block — verified
in built source `src/llama-kv-cache.cpp` ll.323–337 (offload
selection ll.323–328, mosaic block ll.330–337, `ctx_for_buft` l.341).
Drift check: `libllama.1.0.0.dylib` (via `libllama.dylib` symlink)
mtime 2026-12-13 14:12:05, identical to the stored patch mtime
14:12:05 and after `llama-kv-cache.cpp` 14:11:52; experiments
(14:19) postdate both. No stored-vs-built drift.

### R9-2. Experiment artifact (run 2) — PASS

`benchmarks/results/exp_reclamation_20261213_141909.json`
recomputed independently (resident_kb×1024/1048576 = MiB;
report's "MB" table is in these units):

| Arm/cycle | demote→reclaim resident (KiB) | Δ resident | Δ footprint | unmapped | \|Δ\|/unmapped | restore−demote |
|---|---|---|---|---|---|---|
| C c0 | 762300→698292 | −62.508 MiB | −62.512 MiB | 65617920 (62.578 MiB) | 0.9989 | +160 KiB (+0.156 MiB) |
| C c1 | 762860→698780 | −62.578 MiB | −62.578 MiB | 65617920 | 1.0000 | 0 |
| C c2 | 763244→699164 | −62.578 MiB | −62.578 MiB | 65617920 | 1.0000 | 0 |
| D c0 | 700964→581200 | −116.957 MiB | −116.957 MiB | 122707968 (117.023 MiB) | 0.9994 | +100 KiB (+0.098 MiB) |
| D c1 | 701224→581456 | −116.961 MiB | −116.961 MiB | 122707968 | 0.9995 | +224 KiB (+0.219 MiB) |
| D c2 | 701944→582112 | −117.023 MiB | −117.023 MiB | 122707968 | 1.0000 | 0 |

Report table (−62.5 / −117.0, C 744.4→681.9, D 684.5→567.6) matches
cycle-0 values rounded; later cycles drift ≤1.1 MiB in absolutes
with identical deltas. Restore returns within 0.22 MiB of the
demote level in every cycle (well inside 1 MB). `tokens_match_A`
true for B, C, D (A trivially true); token lists manually verified
equal token-for-token, 32/32 each, `first_diverge` null.
`kv_total_mb` = 188.74368 all arms = 4096×46080/10⁶ exactly (run 1
shows 5662.3104 = exactly 30× — the disclosed ×30 formula bug).
Arm B control: **no reclaim keys at all** (no `reclaimed_bytes_*`,
`mem_after_reclaim_*`, `reclaim_s_*`); demote residents across
cycles 721132/721544/721932 KiB (spread 0.78 MiB) and
restore−demote per cycle +24/0/+4 KiB — flat within ±2 MiB.
Run 1 (`…_141440.json`) deltas are identical to the KiB
(−62.508/−62.578/−62.578; −116.957/−116.957/−117.023), corroborating
"run 1 identical deltas". Decision-grade evidence inside the
artifact only; the experiment was not rerun.

### R9-3. Faults artifact + test honesty — PASS

`benchmarks/results/test_reclamation_faults_20261213_141702.json`:
all 6 keys `pass: true` (T1 get_block returned 0; T2 rc=−1; T3
first=24576 second=0; T4 child rc=−11 survived=False; T5 rc=−1; T6
reclaimed=24576 equal=True). Code inspection
(`benchmarks/test_reclamation_faults.py`) is honest: T1 flips the
last byte of the SSD block file (`data[-1] ^= 0xFF`, l.78) after a
real put+move-to-SSD and expects `mosaic_get_block` false (l.81);
T4 runs decode-with-unrestored-KV in a subprocess and passes only
on non-zero rc with no "SURVIVED" marker (ll.101–104, artifact
rc=−11 = SIGSEGV), with the docstring (ll.1–4) explicitly labelling
the crash "misuse detection, NOT a correctness pass"; T5 uses a
`kv_mmap=False` backend and expects `reclaim_block == −1` (ll.39–42),
which depends on the per-instance env unset in
`python/llamacpp_backend.py` ll.96–101 — the untracked on-disk
`…_141645.json` (T5 pass=false, rc=24576) corroborates the report's
"T5 originally failed, fix verified" disclosure. T2/T3/T6 likewise
check exact codes/values (`np.array_equal` for T6, l.62), not
println-only. This audit did not rerun the fault script.

### R9-4. Report honesty — PARTIAL

`research/MOSAIC_V2_RUNTIME_RECLAMATION_REPORT.md` (90 lines):
run-1 errata disclosed (ll.52–53; independently confirmed ×30.0
above, run-1 artifact retained); allocator-retention caveat present
(ll.49–50 shared-process absolutes, ll.61–63 "~180 MB" snapshot
inflation — B snapshot−prefill = 187876 KiB ≈ 183.5 MiB, consistent);
scope limits all stated in §7 (ll.83–90): Linux **NOT TESTED**, ARM
untested, ISWA/recurrent unsupported, transposed refused, concurrent
decode excluded, multi-sequence excluded, single-sequence +
between-decode-steps contract (also l.38), 1.7B reclamation "not
executed". Grep finds no "proves"-for-Linux/ARM overclaim; the only
"Generalization" sentence (l.89) is immediately scoped to
"mechanism is size-generic; 1.7B reclamation run not executed". The
title verdict itself is "PASS (scoped)" (l.3). **PARTIAL evidence
item:** the §2 MADV_FREE/mmap micro-result (200 MB malloc→205 MB,
`madvise(MADV_FREE)` no drop, `munmap` 205→82 MB, ll.18–26) has
**no artifact file and no saved standalone C snippet anywhere in
the repo or git history** (`git log -S MADV_FREE` hits only the
report commit) — it is reproducible from the report text alone
only as an assertion. It is motivational, not load-bearing: the
decisive munmap claim is independently proven by R9-2. Two minor
wording inaccuracies also noted (§4 timings; §3 gap): the
"~5% gap between munmapped bytes and RSS delta" (l.34) does not
match run 2, where |Δ|/unmapped = 0.9989–1.0000 (gap 0–0.11%; the
reported `reclaimed_bytes` already equals the inward-rounded
munmapped bytes, and equals demoted logical bytes exactly);
"restore 0.5–1.1 s" (l.60) understates run-2 D restores
(1.03/1.43/1.17 s, combined restore range 0.44–1.43 s).
Neither affects the decisive deltas/tokens.

### R9-5. Fig14 — PASS

`research/figures/manifests/fig14_reclamation_manifest.json`
source `exp_reclamation_20261213_141909.json` SHA-256 recomputes
to `9a1e65bb7f6bf3eecc7995b52d26552cf39825559febb89b6dea79dbac8482a1`
(13765 bytes) — exact match; script SHA-256
`5563fb50c75238d4ec85892726a7f95b53006b6f695c0e54b0c0d2ea72415983`
also matches disk. `qa_check.py` rerun (interpreter above):
20/20 PASS, including `fig14_reclamation` (exports, headers, PNG
dims, sources/script hash all True).

### R9-6. Frozen / PRIVATE / remote — PASS

`git rev-parse 'mosaic-v1.0^{commit}'` and `rev-list -n1` →
`144094beb72e4b574829a01dfb143e0a4b8b8671` (exact required hash;
annotated tag object `5a74503c…`). `git diff --name-status
144094b… HEAD -- benchmarks/results/`: **32 paths, all `A`
(added), 0 `M`, 0 `D`** — results diff vs tag is add-only.
`gh repo view` → `{"isPrivate":true,
"nameWithOwner":"YuvrajSinghBhadoria2/mosaic","visibility":"PRIVATE"}`.
`git ls-remote origin
refs/heads/research/mosaic-v2-runtime-reclamation` →
`a830b8f85f1408aa7f611a0562768e7b3e74bf54`, **equal to local HEAD**
`a830b8f85f1408aa7f611a0562768e7b3e74bf54` at verification time.
This audit append is uncommitted and unpushed, so once the parent
session commits it, local will be one commit ahead of remote
until pushed — expected divergence, not a pre-existing mismatch.
(Pre-existing untracked `…_141645.json` noted in R9-3 is not part
of the committed results diff.)

### R9-7. Tests — PASS

`./build/mosaic_tests` → `136 passed, 0 failed` (exit 0).
`/usr/local/bin/python3 benchmarks/orchestrator.py validate` →
`VALIDATE: PASS — frozen tag intact, results add-only, manifests
verify` (7 code-file drifts vs v1.0 manifest reported info-only,
exit 0).

### R9 overall

**PASS (scoped) — the report's PASS claim is affirmed within its
stated scope** (macOS x86_64, 135M, F32 dim0 KV, single sequence,
between-decode-steps). In detail: (1) patch byte-identical to the
built llama.cpp tree (SHA-256 `47e1da0b…`, 459 lines), all required
mechanisms present (mmap buft, hole registry, inward-rounded
`kv_reclaim` with dim0+F32+buft guards, `ensure_mapped` in
`copy_in`, env substitution after offload), lib mtime consistent
with no drift. (2) Run-2 artifact recomputes exactly: C −62.508/
−62.578/−62.578 MiB and D −116.957/−116.961/−117.023 MiB
demote→reclaim (resident = footprint), ratios 0.9989–1.0000 to
munmapped bytes (65617920 / 122707968), restore within 0.22 MiB,
tokens 32/32 exact all arms, B flat with no reclaim keys; run 1
identical deltas with the disclosed ×30 `kv_total_mb` bug.
(3) Faults 6/6 pass in the committed artifact with honest test
code (T1 last-byte flip→reject, T4 subprocess rc=−11 expected
crash, T5 non-mmap rc=−1 after the env-unset fix).
(4) **PARTIAL on evidence completeness only:** report honesty
otherwise passes (errata, allocator caveat, full §7 scope limits,
no Linux/ARM/general overclaims), but the §2 MADV_FREE
micro-result is text-only with no saved snippet/artifact, and two
minor wording slips (~5% gap; restore-time range) do not match
run 2. (5) Fig14 manifest hashes match disk; QA 20/20 on rerun.
(6) Tag exact, results add-only 32 A/0 M/0 D, repo PRIVATE,
remote runtime-reclamation == local HEAD `a830b8f…`.
(7) 136/136 tests, orchestrator VALIDATE PASS. No FAIL items
against the scoped PASS claim; the PASS claim must not be read
beyond macOS x86_64/135M/single-seq/between-steps — Linux, ARM,
and 1.7B reclamation remain NOT TESTED as the report states.
This append is uncommitted and unpushed.

---

## Round-10 verification (V3)

Independent skeptical audit, branch `research/mosaic-v3`, local HEAD
`95edeb876a41addb42f61a57c6c70fe592d9c8c9` at verification.
Verified from raw files/execution; main-agent claims not trusted.
No experiments rerun. Allowed executions used: `git`/`gh`,
`benchmarks/orchestrator.py validate`, `./build/mosaic_tests`
(plus `build-v3asan/`/`build-v3tsan/` binaries, §R10-7),
`research/figures/scripts/qa_check.py` (with
`PATH=/usr/local/bin:$PATH python3`; shell-default shim lacks
matplotlib), and python JSON/code recomputation (including a
standalone extraction of `replay()` on the schedule-derived
trace, §R10-3). Only this file modified by this audit
(`qa_check.py` regenerated `FIGURE_QA_REPORT.md` byte-identically;
`git status` clean there). Pre-existing untracked
`benchmarks/exp_policies.py` noted in §R10-3 was already present
before this audit and was not created by it. Not pushed/committed.

| # | Item | Verdict |
|---|---|---|
| 1 | Linux artifact + GH run 49092627835 + workflow | **PASS** (scoped; footprint/method-string nits §R10-1) |
| 2 | Multiseq artifact + backend + patch stream fix | **PARTIAL** — artifact/backend PASS; literal `k_stream.at(strm)` count is 3, not 6 (=6 only counting K+V, §R10-2) |
| 3 | Policies (latest artifact, `replay()`, labelling) | **PARTIAL** — numbers/oracle PASS; `cost_adaptive` is schedule-peeking heuristic, not measured-cost controller; generator script untracked at HEAD (§R10-3) |
| 4 | Reps10 artifact + script | **PASS** (token-flag scope caveat §R10-4) |
| 5 | C8 exploratory | **PASS** (as recorded; not recomputable from that file alone) |
| 6 | Explorer + fig15 + QA rerun | **PASS** |
| 7 | Frozen / PRIVATE / remote / tests / validate / sanitizers | **PASS** (sanitizer binaries + TSan log; tracker still lists sanitizers BACKLOG, §R10-7) |

### R10-1. Linux artifact — PASS

`benchmarks/results/exp_reclamation_linux_49092627835.json`:
`platform=="linux"`, `raw_ids==true`, arms A/C/D only.
Recomputed resident deltas (`mem_after_reclaim_c0 - mem_after_demote_c0`):

- C: `254724 - 271780 = -17056 KiB` exact; `reclaimed_bytes_c0=17498112`
  = 17088 KiB (32 KiB above the resident drop, 0.19%).
  Footprint delta is only `271540-271780=-240 KiB` — the claim is a
  *resident* delta on Linux, not footprint.
- D: `244380 - 276332 = -31952 KiB` exact; `reclaimed_bytes_c0=32718848`
  = 31952.0 KiB exactly. Footprint unchanged (278912 both).

`tokens_match_A==true` for A, C, D; token lists verified equal
token-for-token (32 each, first values `[1757,829,468,4069,...]`,
`first_diverge==null` all arms). `minflt`/`majflt` present in all
13 memory snapshots (e.g. D after_prefill 178495/1, after_reclaim
179996/1). Nit: top-level `method` string still reads
“mach TASK_VM_INFO …” despite `platform=linux` — stale string,
fields themselves are the Linux samples.

Cross-check `gh run view 49092627835`: `conclusion=success`,
`status=completed`, event `push`, `headSha=d694ec42b77183bd61254b8377e62de78601bfe5`,
workflow “Linux runtime reclamation (manual)”, single job
`linux-reclaim` (151012380279) success, all steps success.
Log lines confirm the experiment step (`--arms A,C,D`, `tail -6`
so only arm D is visible): `arm D: match=True prefill=3.0s
mem_after_prefill_res=274456KB reclaimed_c0=32718848
mem_after_reclaim_c0=244380` — matching the committed artifact's
D values exactly (the runner wrote
`exp_reclamation_20261213_092907.json`; the committed file is
that artifact renamed to `..._linux_49092627835.json`), plus
`136 passed, 0 failed` (core build step) and fault lines
`PASS T2/T5/T3/T6/T1/T4` ending `6/6 fault checks PASS`.

Workflow `.github/workflows/linux-reclaim.yml` at HEAD matches:
`workflow_dispatch` + `push` with
`paths: [".github/workflows/linux-reclaim.yml"]` (ll.7–10, still
present, comment says TEMP for first run), patch apply
`git -C llama apply ../mosaic/research/llamacpp_kv_accessor.patch`
(l.28), tiny GGUF generation `gen_tiny_gguf.py /tmp/tiny-llama.gguf`
(ll.42–43), experiment `--arms A,C,D` (ll.50–51, `set -o pipefail`).

### R10-2. Multiseq — PARTIAL (count wording)

`benchmarks/results/exp_multiseq_20261213_144517.json`:
`seq0_tokens_match=true`, `seq1_tokens_match=true`,
`seq1_isolated_during_seq0_reclaim=true`,
`seq0_reclaimed_bytes=23592960` (=22.5 MiB / 23.6 MB decimal),
`seq0/seq1_first_diverge=null`, plen 512, gen 24. Exact as claimed.
(The earlier `..._144457.json` with `seq0=false` is retained in
tree as the failure trail, superseded by 144517.)

Backend (`python/llamacpp_backend.py`, commit `04f6fd0` diff
inspected): `n_seq_max` parameter threaded to
`params.n_seq_max` (ll.94–96,165), per-seq positions
`_pos_per_seq`/`position_of` (ll.167,254–255), per-seq
`_decode_one/step/prefill_seq` (ll.209–255), and per-seq
`get_kv_block/set_kv_block/reclaim_block(seq=...)` forwarded to
`llama_kv_copy_out/in/reclaim` (ll.260–283). Nit: module
docstring ll.13–14 still says “Verified scope: single sequence
(n_seq_max=1)” — stale after Phase C.

Patch stream fix: literal
`grep -c "k_stream.at(strm)" ~/open-discovery/llama.cpp/src/llama-kv-cache.cpp`
= **3** (ll.611,647,703), and the stored
`research/llamacpp_kv_accessor.patch` also contains exactly
those 3 `k_stream.at(strm)` lines (patch ll.265,301,357) — so
the brief's literal expectation “count==6” is **not** met for
`k_stream` alone. Counting K+V pairs
(`k_stream.at(strm)` + `v_stream.at(strm)`) gives 6 accesses
(3 functions: copy_out ll.611–612, copy_in ll.647–648, reclaim
ll.703–704; patch ll.265–266,301–302,357–358), identical in
live tree and stored patch. Substance PASS (stream-aware in
all three patch functions); literal count claim PARTIAL/FAIL
as worded. Additional fidelity check: stored patch is
byte-identical (20078 bytes, SHA-256
`275c0d9deb810e7529f4e9a335bb6a859ae85384ebb7b220438a1553ef5096c2`)
to the live llama.cpp 5-file diff.

### R10-3. Policies — PARTIAL

Latest artifact `exp_policies_20261213_144703.json` (1588 B):
wasted `static_oldest=148, lru=172, lfu=147, cost_adaptive=122,
oracle=122`, demotions 196/policy, `live_lru={seq0_match:true,
seq1_match:true, seq1_reclaimed_bytes:24330240}`,
`interleaved_prefix_matches_solo24={"0":true,"1":true}`,
trace_token_counts `{0:88, 1:56}`. A standalone re-execution of
the `replay()` function extracted from
`benchmarks/exp_policies.py` on the schedule-derived 144-step
trace (`PHASES` ll.28) reproduces the stored per-policy dict
**exactly** (all fields). Arithmetic anchors: 4 boundaries ×
49 demotions (74 blocks − `int(74*0.35)=25` keep) = 196;
`blocks_per_seq=37=(512+88)//16` ✓.

Oracle: truly future-only offline. `replay()` ll.90–93 builds
`fut_seqs` from `trace[bnd : bnd+next_phase]` (future steps),
and ll.106 ranks blocks with seq ∉ `fut_seqs` first. Labelled
“future-access knowledge, non-deployable bound” (script header
l.8; fig15 stats_method “oracle = future-access bound,
non-deployable”). **PASS for oracle.**

`cost_adaptive`: **not** the real measured-cost controller and
not cost-based as coded. Ll.102–105 rank by
`(0 if seq in cold_seqs else 1, last_access)`, where
`cold_seqs` (ll.83–89) is derived from the *next* phase of the
known `PHASES` schedule — i.e. the same future-schedule
information that defines the cold set the metrics score
against. Block size is uniform (`BPT` constant ll.60), so the
header's “largest size/restore-cost ratio first” (ll.6–7) is
not implemented; the inline comment (ll.102–104) more honestly
calls it a “measured-cost ranking stand-in, labelled”.
Consequence: `cost_adaptive==oracle` (122/122, recall 1.0) is
by construction on this trace, not evidence a deployable
heuristic achieves the oracle bound generally. Mitigating
honesty: fig15 script ll.4–5 states exactly this
(“cost_adaptive==oracle here because the workload's cold set
is exactly the inactive sequence (stated, not hidden)”), and
neither the explorer V3 section nor fig15 calls this policy
“the adaptive controller” (grep: explorer/fig15/trackers list
`cost_adaptive` only as a replay policy row). Verdict: numbers
and oracle PASS; labelling PARTIAL — honestly disclosed in
fig15/code comments, but any reading of `cost_adaptive` as a
deployable cost controller would be an overclaim.

Provenance defect: `benchmarks/exp_policies.py` is **untracked**
at HEAD (`git status --short` → `?? benchmarks/exp_policies.py`;
`git ls-files` absent), while its artifacts
(`..._144636.json`, `..._144703.json`) were committed in
`97bde60` without the script. A fresh clone therefore cannot
reproduce the artifact via the script's own “Reproducible:
python3 benchmarks/exp_policies.py” instruction (l.14) — the
file exists only in this working tree. This auditor verified
the on-disk script, but committed-tree reproducibility FAILs
until the script is committed. (Technical-debt doc l.5 does
disclose “Policy trace is schedule-derived … not modeled”.)

### R10-4. Reps10 — PASS

`exp_reps10_20261213_150351.json`: `tokens_match_all_reps=true`;
n=10 both arms (10 walls each). Medians recomputed with
`statistics.median` match stored exactly: unmanaged
**3.707111157476902** (stored `median=3.707111157476902`),
adaptive **0.5472302305861376** (stored same). “~3.7s
unmanaged” ✓ (explorer “3.71s”, “adaptive … 0.55s (excl.
common prefill)” ✓). Caveat on wall definition (script):
adaptive walls sum only `snapshot+demote+restore+gen2`
(excludes `prefill_gen1_s` median 3.4501 and `evict_zero_s`,
which are reported separately in `phase_stats`) — disclosed in
explorer wording, not a like-for-like end-to-end median.

Script `benchmarks/exp_reps10.py` (tracked, `51079d1`):
randomizes order per rep (`rng=Random(20261213)`,
`rng.shuffle(order)`, ll.27–32) ✓ and establishes the warm-up
reference before the loop (`ref_toks = unmanaged(MODEL, ids)
# warm-up + deterministic reference`, l.25), against which
managed arms are diverge-checked. Caveat: `match_all` is
updated only in the adaptive branch
(`r["first_diverge_idx"] is None`, l.39) — unmanaged reps'
tokens are not per-rep checked in the artifact (the variable
is initialized from the single pre-loop unmanaged ref run).
Flag name slightly overstates its scope; adaptive-vs-ref
matching (the substantive check) is what was verified.

### R10-5. C8 exploratory — PASS (as recorded)

`analysis_c8_bias_exploratory.json`: int8 `highL->lowL`
`{scale:0.647, MAPE_before:3.4, MAPE_after:35.2, n_eval:2}` —
bias correction **worsens** MAPE 3.4→35.2 as recorded ✓
(int8 `lowL->highL` unchanged 42.1→42.1, scale 1.0; ssd
improves in both directions on n=2–3, fp16/zlib/recompute
“n=3 too small”). File `status`: “EXPLORATORY split-half …
NOT a C8 revision (historical C8 FAIL preserved)”. Tracker
marks it `COMPLETED_NEGATIVE`; tech-debt l.6 says “bias
correction rejected exploratory”. No C8-revision overclaim.
Note: the file stores only aggregate scales/MAPEs (no raw
cells), so 3.4/35.2 are verified as recorded, not recomputed
from cell-level data in this artifact.

### R10-6. Explorer / fig15 — PASS

`research/explorer/index.html` l.90 contains the Linux arm
rows (“Linux arm C −16.7 MB / 17.5 MB / True”, “Linux arm D
−31.2 MB / 32.7 MB / True”, source
`exp_reclamation_linux_49092627835.json` — conversions check:
−17056 KiB = −16.656 MiB → −16.7; −31952 KiB = −31.20 MiB →
−31.2; munmapped decimal MB 17.498→17.5, 32.719→32.7) and the
isolation line (“seq0 match=True, seq1 match=True, seq1
isolated during seq0 reclaim=True, seq0 reclaimed=23.6 MB”,
source `..._144517.json`; 23592960 B = 23.59 MB decimal ✓),
plus the policies table (148/172/147/122/122) and reps10 line
(3.71s / 0.55s / True) — all matching §R10-1/3/4 artifacts.
Builder `build_explorer.py` ll.113–133 generates these from
the artifacts (not hand-typed values).

Fig15 manifest (`fig15_policies_manifest.json`): sole source
`exp_policies_20261213_144703.json` SHA-256
`bf5aaa841a3aaecf1fa1ece9b9da30624b6ccae3e70d8cdd7bacd9c268c8b6ad`
(1588 B) recomputes exactly ✓; script hash `f3e60fc2…` also
matches disk ✓. `qa_check.py` rerun: **21/21 PASS**
(“wrote … FIGURE_QA_REPORT.md (21/21 PASS)”), fig15 all
checks True; report byte-unchanged after rerun.

### R10-7. Frozen / PRIVATE / tests / validate / sanitizers — PASS

- Tag: `mosaic-v1.0^{commit}` =
  `144094beb72e4b574829a01dfb143e0a4b8b8671` exact.
- Results diff vs tag (`mosaic-v1.0..HEAD`,
  `benchmarks/results/`): **45 paths, all `A`, 0 `M`, 0 `D`** —
  add-only ✓.
- `gh repo view` → `{"isPrivate":true,
  "nameWithOwner":"YuvrajSinghBhadoria2/mosaic",
  "visibility":"PRIVATE"}` ✓.
- Remote: `git ls-remote origin refs/heads/research/mosaic-v3`
  = `95edeb876a41addb42f61a57c6c70fe592d9c8c9` **== local HEAD**
  at verification ✓ (this append is uncommitted/unpushed, so
  local will be one ahead once the parent commits it).
- `./build/mosaic_tests` → **136 passed, 0 failed** ✓.
- `orchestrator.py validate` → `VALIDATE: PASS — frozen tag
  intact, results add-only, manifests verify` (exit 0; “7 code
  files drifted vs v1.0 manifest (expected)” info-only) ✓.
- Sanitizers: `build-v3asan/mosaic_tests` exists (Dec 13 14:57;
  `MOSAIC_SANITIZERS=ON`, `flags.make` carries
  `-fsanitize=address,undefined`; auditor run tail:
  **136 passed, 0 failed**, no ASan report). `build-v3tsan/`
  binary exists (14:58; `CMAKE_CXX_FLAGS=-fsanitize=thread`);
  auditor run: **136 passed, 0 failed**; persisted
  `/private/tmp/tsan_run.log` (14:58, 4347 B) ends
  “136 passed, 0 failed” with 0 ThreadSanitizer/WARNING lines.
  Judged from present binaries + log: **PASS**, with the note
  that no sanitizer PASS is committed in-repo and
  `MOSAIC_V3_IMPLEMENTATION_TRACKER.md` still lists
  “I sanitizers rerun | BACKLOG” (also B/F/J stale:
  Linux-reclaim and reps/fig15 trackers still read
  IN_PROGRESS/BACKLOG despite committed artifacts — doc lag,
  flagged, numbers unaffected).

### R10 overall

**PARTIAL — the V3 quantitative core verifies; two
provenance/labelling defects and stale docs bar a clean PASS.**
Passing as recomputed from raw artifacts/execution: (1) Linux
runtime reclamation on GH run 49092627835 (success; C resident
−17056 KiB vs 17498112 B unmapped, D −31952 KiB exact vs
32718848 B, platform=linux, tokens 32/32 exact all arms,
minflt/majflt present, faults 6/6 in log, workflow
dispatch+path-push/patch/tiny-GGUF/arms A,C,D confirmed);
(2) multiseq artifact 144517 (both seqs match, isolated true,
23592960 B) with real per-seq backend changes and a stored
patch byte-identical to the live tree; (4) reps10 n=10 both
arms, medians 3.7071/0.5472 exact, randomized order + warmup
ref in script; (5) C8 exploratory int8 highL→lowL worsens
3.4→35.2 and is explicitly NOT a C8 revision; (6) explorer
Linux/multiseq/policies/reps sections match artifacts, fig15
manifest source+script hashes match, QA rerun 21/21;
(7) frozen tag exact, results add-only (45 A/0 M/0 D), repo
PRIVATE, remote v3 == local HEAD `95edeb8…`, 136/136 tests,
orchestrator VALIDATE PASS, ASan/TSan binaries present and
auditor-run clean 136/136.

Defects preventing PASS: (i) §R10-2 literal stream count —
`k_stream.at(strm)` is 3, not 6 (6 only as K+V; substance
correct, wording wrong wherever “6” is claimed for
`k_stream.at(strm)` alone); (ii) §R10-3 `cost_adaptive` is a
schedule-peeking replay heuristic (next-phase cold set,
uniform block sizes), equal to oracle by construction — fig15
and code comments disclose this, but it is not evidence for a
deployable measured-cost controller, and its generator
`benchmarks/exp_policies.py` is untracked at HEAD so the
committed tree cannot reproduce the policies artifact;
(iii) minor stale labels (backend “single sequence” docstring,
Linux artifact “mach” method string, V3 trackers still
IN_PROGRESS/BACKLOG for completed Linux/reps/sanitizers/
explorer items, reps10 token flag covering only adaptive
arms). None of these overturns the Linux/multiseq/reps10/C8/
QA numbers above; the policies claim must be read as
“offline replay on a schedule-derived trace”, exactly as
fig15 states, not as a controller result. This append is
uncommitted and unpushed.
