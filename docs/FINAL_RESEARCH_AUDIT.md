# MOSAIC — Final Research Audit (independent verification)
> **Addendum 2026-12-14 (superseding evidence, original snapshot preserved below):**
> C1 bootstrap was subsequently computed (BENCHMARK_RESULTS.md: 95% CI [0.6457, 0.9518],
> formal legs PASS at n=5 cap). C7 Exp F run: ΔPPL +0.171% (pass leg) but argmax-vs-RAM
> 242/256 = 94.5% < 98% → **C7 FAIL**. C8 Exp J run (frozen params): int8 MAPE 26.6%
> bias +22.7%, ssd bias −18.5% → **C8 FAIL**. Lines below stating "never computed/run"
> for C1-bootstrap/C7/C8 are superseded by those remediation results; C2/C4/C10
> verdicts below remain as originally audited. See BENCHMARK_RESULTS.md remediation.

Date: 2026-12-12. Auditor role: independent re-computation from raw files.
**No existing benchmark result was modified.** Audit computations read
`benchmarks/results/*` only; audit builds (`build_audit*`) and regenerated
caches were deleted afterwards. Verdicts: **PASS** = reproduced from raw
evidence; **PARTIAL** = partly supported / caveated; **FAIL** = contradicted
or unsupported; **NOT TESTED** = claim's experiment never run.

## 1. Headline ratios — reproduced directly from raw CSVs

Method: median of `makespan_excl_prefill_s` per policy (n=5), exactly as in
`exp_workload_shift.py`; cross-checked against the JSON summaries (diff = 0).

| Comparison | Reported | Recomputed from raw CSV | Verdict |
|---|---:|---:|---|
| v2 adaptive / static_ssd | 0.80× | **0.8036** (3.333984 / 4.148555) | **PASS** |
| v2 adaptive / static_int8 | 1.96× | **1.9606** (3.333984 / 1.700464) | **PASS** |
| v1 adaptive / static_ssd | 1.105× | **1.1050** (4.130514 / 3.738059) | **PASS** |
| v2 "20% improvement" | 20% | 1 − 0.8036 = 19.6% | **PASS** (rounding) |

Supplementary (audit-computed, paired by repeat): v2 adaptive/SSD paired
ratios = [0.646, 0.952, 0.693, 0.776, 0.719] — all <1, median 0.719. v1
paired ratios all >1 ([1.128, 1.209, 1.105, 1.046, 1.128]). The reported
0.80× is the (more conservative) ratio-of-medians, not cherry-picked.

**Formal pre-registered C1 caveat (PARTIAL):** `EXPERIMENT_DESIGN.md:85`
requires median ratio ≤0.90 **and bootstrap 95% CI upper <1.00**. The median
leg passes (0.804); the bootstrap leg was **never computed** (no bootstrap
code exists in the repo — grep-verified). C1-as-preregistered is therefore
**not formally established**, only its median component. With n=5 a bootstrap
CI would in any case be fragile; the paired-ratios above are the strongest
honest evidence available in the raw data.

## 2. Claim-by-claim verification

### Workload-shift benchmarks (v1: `workload_shift_20261212_165523.{csv,json}`, v2: `workload_shift_v2_20261212_170718.{csv,json}`)
| Claim | Verdict | Evidence |
|---|---|---|
| All v1/v2 medians & ranges in BENCHMARK_RESULTS | **PASS** | Recomputed == JSON == reported (rounded), diff 0.0 |
| Token-exact 64/64, all policies, all repeats (argmax leg) | **PASS** | `match0=match1=32` in all 70 rows |
| Budgets/footprints: ram 26.5MB, zlib 24.6MB, fp16 13.3MB, int8 6.8MB, ssd/recompute 0 | **PASS** | `ram_used` (end-of-run) per policy; statics' footprints are phase-invariant |
| Tight budget 8.07MB = 0.30×26,910,720B | **PASS** | Arithmetic verified; total KV = (278+242+64)×46,080 = 26,910,720 ✓ |
| int8 compliant / fp16 non-compliant at tight budget | **PASS** | 6,773,760 ≤ 8,073,216 ✓; 13,271,040 > budget ✓ (labels correct) |
| Place_s v1 adaptive 2.44s vs ssd 1.73s (diagnosed cause) | **PASS** | Recomputed medians 2.439 / 1.734 |
| v2 place share "~35% of adaptive makespan" | **PASS** | Median place/excl = 0.347 |
| Recompute driver tokens fed = 1,656/run; manager counter 475,440 is requests | **PASS** | `replay_tokens`=1656 in CSV; `recompute_tokens`=475440 explained in driver code |
| Recompute restore "~92% of makespan" | **PARTIAL** | Recomputed median share = **90.2%** (v2), range 89.7–90.7% — report overstates by ~2 pts |
| Adaptive decisions exclusively `ssd_raw` | **PASS** | v1: 9,736/9,736; v2: 10,291/10,291 `ssd_raw` in decision CSVs |
| Prompt token counts 278/242 | **PASS** | Re-tokenized audit-side: 278 / 242 ✓ |
| Model SHA-256 in JSON | **PASS** | Actual file hash == `5a139571…6bba83` ✓ |

### Crossover (`crossover_20261212_171211.{csv,json}`)
| Claim | Verdict | Evidence |
|---|---|---|
| Replay/SSD ratios 77/74/82/93/101×, "73–101×", no crossover | **PASS** | Raw `replay_vs_ssd_ratio`: 77.47/73.53/82.16/93.26/100.55 |
| SSD restore 0.27–0.39 GB/s; codec restores at L=1024 (0.172/0.054/0.032/0.246s, replay 17.27s) | **PASS** | Raw row L=1024 matches |
| Per-token replay table | **FAIL (one cell)** | L=64 reported **0.0115** vs raw `replay_s_per_token` **0.009138** (0.5848s/64). L=128–1024 cells correct. Ratios unaffected (computed from totals) |
| Paper "replay 9.8–16.9 ms/token" | **PARTIAL** | Raw range is 9.14–16.86 ms/tok; lower bound excludes L=64 |
| SSD write 8.7 ns/B, read 0.57 ns/B | **FAIL (traceability)** | Values appear only in run stdout; **absent from all files in `benchmarks/results/`** (crossover JSON has only rows+verdict). Cannot be verified from raw artifacts |
| Zlib ≈0.93× on FP32 KV | **PARTIAL** | No raw artifact (terminal output of `baseline_check.py`). Audit rerun reproduced 2,619,623/2,810,880 = 0.9320 from the live script, but the claim rests on rerunning, not on stored raw data |
| INT8 ≈0.25×, FP16 0.5× | **PASS (by construction+test)** | Codec layouts; C++ test asserts INT8 ratio ∈ (0.24,0.27) and passes. Not a benchmark-file measurement |

### Baseline (Phase 1)
| Claim | Verdict | Evidence |
|---|---|---|
| Oracle↔native argmax 12/12, logit max-diff 0.474 | **PASS (reproduced)** | Audit reran `baseline_check.py --n 12`: `12/12, maxdiff=0.473888`, streams identical. Note: no raw output file is stored for this check (stdout only) |
| "All 7 policies token-exact at gen16 pilot" | **PARTIAL (wording)** | 7-policy evidence is gen12 (`baseline_check`); the gen16 pilot2 CSV contains only 5 policies (all 16+16 ✓) |

### Ablations (`ablations_20261212_171733.csv`, 32 rows)
| Claim | Verdict | Evidence |
|---|---|---|
| Block-size medians (adaptive 1.684/1.273/1.079/0.882; ssd; int8) | **PASS** | Recomputed identical (n=2/cell) |
| Budget medians 1.479/1.316/1.077/0.840, monotonic | **PASS** | Recomputed identical |
| All token-exact | **PASS** | match 16+16 all rows |

### Tests & build
| Claim | Verdict | Evidence |
|---|---|---|
| 68/68 C++ tests | **PASS** | Existing binary: 68/0. Static `CHECK(` sites = 62; runtime count 68 (codec loop iterates). Fresh Release build (audit `build_audit`): build exit 0, **68/0**, `hw_probe` exit 0, AVX2/F16C/FMA true, AVX-512 false |
| ASan+UBSan 68/68, no reports | **PASS** | Independently rebuilt by audit (`-DMOSAIC_SANITIZERS=ON`, Debug): exit 0, **68/0** |
| Clean-build instructions (`docs/BUILD.md`, `docs/TESTING.md`) | **PASS** | Auditor executed the documented cmake/build/test/hw_probe sequence from scratch successfully. Note: `baseline_check.py` additionally requires copying `libq8.dylib`/`libmosaic.dylib` (documented in TESTING.md) |
| Hardware detection (6C/12T, 16GiB, AVX2) | **PASS** | `hw_probe` JSON matches `docs/HARDWARE.md` |

## 3. Pre-registered criteria C1–C10 (EXPERIMENT_DESIGN.md) — audit verdicts
| # | Criterion | Verdict | Basis |
|---|---|---|---|
| C1 | Adaptive ≥10% beats best lossless-compliant static (median ≤0.90 **and** bootstrap CI <1.00) | **PARTIAL** | Median leg PASS (0.804; paired median 0.719, all paired <1). Bootstrap leg **never computed** → formal PASS not established. Lossless-only comparison class follows pre-registration (`:175-177`) |
| C2 | Stable/ample ≤1.05× RAM-only | **FAIL (unsupported)** | Exp A/C never run. BENCHMARK_RESULTS infers support from the v2 adaptive<SSD gap, which does not test C2 |
| C3 | Stable/tight ≤1.10× best static | **NOT TESTED** | No constant-budget stable experiment |
| C4 | Controller ≤2% e2e, per-decision p95 ≤5ms | **FAIL** | Authors admit not met as defined; place_s bundles SSD work (34.7% v2); per-decision p95 never instrumented |
| C5 | Accounted KV ≤ budget+1 block at ≥99% points, never >+2 | **PARTIAL** | Code loop + unit tests + end-of-run state consistent; **raw CSVs contain no tight-phase accounted-RAM time series**, so the 99% claim cannot be verified from artifacts |
| C6 | Lossless argmax 100% **and** logit max-diff ≤1e-3 | **PARTIAL** | Argmax leg PASS everywhere. Logit max-diff leg **never measured** in H/G (driver records no logits) |
| C7 | INT8 transparent: argmax ≥98% **and** PPL Δ ≤+2% | **FAIL (transparency not established)** | Argmax 100% on workload ✓; **perplexity never computed** (grep: zero perplexity code/results). Authors correctly label PARTIAL; claim must stay downgraded to "lossy, empirically argmax-preserving on this workload" |
| C8 | Held-out MAPE ≤20/25/20%, bias ±10%, crossover ×1.5, agreement ≥80% | **NOT VERIFIED** | Exp J never run; no MAPE code exists. Near-crossover is moot (no crossover found) but prediction-accuracy claim is entirely unevaluated. (BENCHMARK_RESULTS also loosely cites "MAPE ≤30%", which is the design's FAIL threshold, not its PASS thresholds) |
| C9 | Oracle regret ≤1.15× | **NOT TESTED** | Ex-post oracle never constructed (not claimed anywhere — correct) |
| C10 | Concurrency ≤1.00× best static | **NOT TESTED** | Exp I (1/2/4 contexts) never run (2-seq switching ≠ I protocol) |

## 4. Missing / reduced experiments vs pre-registration
- **INT8 perplexity (Exp F/C7): MISSING.** No PPL code or data. Required before any INT8-transparency or quality-matched claim.
- **Held-out cost-model MAPE (Exp J/C8): MISSING.** No frozen-parameter protocol, no MAPE/bias/agreement numbers.
- **Exp A (stable ample/tight), B (single-seq mid-run pressure step), C (length sweep 128→4096), E (SSD warm/cold/F_NOCACHE/random/single-file), I (concurrency 1/2/4): NOT RUN.** E matters: all SSD numbers are warm-page-cache, per-block-file, fsync-on.
- **Exp H executed at reduced scale** vs §7 design: prompts 278/242 tok (design 1024), gen 32 (design 128), quantum 8 (design 16), block 16 (design default 64), **one** budget trace (high→low→high; design also constant-high and constant-low), no 1.7B subset, no bootstrap/Wilcoxon. Directionally faithful, materially smaller.
- **Exp G grid** L=64–1024 only (design 0–4096); no per-method logit diffs (C6 leg).
- **Mid-decode per-step compression-tax regime never implemented**: driver only compresses dormant blocks at switch-out. Paper §7 discusses the per-step tax as framing — it is **unmeasured hypothesis**, not a result.

## 5. Paper draft (`research/PAPER_DRAFT.md`) — unsupported items
| Location | Issue | Verdict |
|---|---|---|
| Abstract numbers (3.33 vs 4.15s, 1.96×, 73–101×, no crossover) | All reproduce from raw (see §1–2) | **PASS** |
| §2 Background | Placeholder instruction text "(Summarize LITERATURE_REVIEW…)" — section unwritten | **FAIL (incomplete)** |
| §4 "Zlib ≈0.93×" | No raw artifact (see §2) | **PARTIAL** |
| §5 "decision compute negligible after v2" | Never instrumented separately from place_s | **FAIL (unsupported as measured claim)** |
| §5 C1 "0.80 PASS (v2)" | Omits uncomputed bootstrap leg of the pre-registered criterion | **PARTIAL (overstates formality)** |
| §7 per-step quantization tax | Regime never run (see §4) | **FAIL (unmeasured)** |
| §8 "[RESULT if run]" for 1.7B | Honestly marked placeholder; 1.7B never run | **PARTIAL (incomplete)** |
| §9 conclusion scope ("ONLY in lossless budget-compliant regime") | Matches evidence incl. INT8 refutation | **PASS** |

## 6. Overall verdict

- **Arithmetic integrity: PASS.** Every headline median, range, ratio
  (0.8036×, 1.9606×, 1.1050×), token-exactness count, footprint, decision
  count, and ablation median reproduces exactly from raw CSV/JSON. Two
  minor numeric blemishes: crossover L=64 per-token cell (0.0115 vs raw
  0.009138) and "~92%" restore share (raw ~90.2%).
- **Traceability: PARTIAL.** Baseline 12/12, zlib 0.93×, and SSD ns/B
  rates have no stored raw artifacts (stdout-only); all three were
  reproduced or are consistent under audit rerun, except the SSD rates,
  which remain unverifiable from files.
- **Tests/build: PASS.** 68/68 verified three ways (existing binary,
  fresh Release, fresh ASan+UBSan); clean-build instructions executed.
- **Pre-registered claims: PARTIAL/FAIL.** C1 median leg passes, formal
  bootstrap leg missing; C2 unsupported; C4 fails; C5/C6 partial (missing
  tight-phase series / logit diffs); C7 fails on missing perplexity;
  C8/C9/C10 untested. Experiments A/B/C/E/I/J missing; H/G run reduced.
- **Publication readiness: NOT READY.** Blocking gaps: unwritten §2,
  placeholder §8, missing bootstrap CI, missing perplexity (C7) and
  held-out MAPE (C8), missing logit-diff leg (C6), stdout-only numbers
  (SSD rates, zlib ratio, baseline) needing raw artifacts, and the
  L=64 table cell + ~92% figure needing correction (in the summary docs,
  which this audit deliberately did not modify).

The core empirical story — adaptive placement beats static SSD by ~20% in
the lossless-compliant regime, loses ~2× to INT8, and recompute never
crosses over — is supported by the raw data. Everything beyond that story
in the current documents should be read as preliminary.
