# MOSAIC — Execution Log

## Iteration 1 — Phase 0 audit (2026-12-12)

Commands run (workspace `/Users/apple/llm inferene cpu`, initially empty):
- `ls -la`, `find`, `git status` → workspace empty except `.opencode/`; not a git repo.
- `system_profiler SPHardwareDataType`, `sysctl` (cpu brand, cores, memsize,
  features, caches), `sw_vers`, `df -h`, `diskutil list`, `clang/cmake/git/python3 --version`,
  `vm_stat` → hardware record in docs/HARDWARE.md.
- Searched home dir: found `~/open-discovery/torchless` and
  `~/open-discovery/llama.cpp` (@76f186d). Inspected Torchless README, model.py,
  engine.py, kernels/q8lib.py, kernels/q8_gemv.c (full forward + KV layout).
- Torchless smoke: `cd ~/open-discovery/torchless && python3 smoke.py` → PASS
  (GEMV 0.0026s; forward argmax=198; generate works).
- GGUF metadata probe (135M): 30 layers, kv_dim 192 → 46,080 B KV/token fp32.
- Quick SSD probe: 16 MiB write+fsync 0.027s, warm read 0.012s (order-of-magnitude only;
  rigorous microbenchmarks in Phase 7).
- zlib present (SDK header, /usr/lib/libz). numpy 2.2.6.

Decisions: D1 backend=Torchless vendored+patched; D2 C++17 core; D3 block
semantics; D4 cost units; D5 runtime feature detection (DECISIONS.md).

Subagents launched (background): literature review + related-work matrix;
experiment design. Awaiting results; will verify before merging.

Blockers: none. `/tmp/ref` absent → cannot re-run upstream llama.cpp parity
binary; MOSAIC oracles are Torchless-internal (see KNOWN_ISSUES.md).

## Iteration 2 — C++ core + Torchless integration (2026-12-12)
- Implemented `include/mosaic/` + `src/`: HwInfo (cpuid/sysctl//proc runtime
  detection), PressureMonitor (macOS host_statistics64 / Linux meminfo),
  codecs (Raw/Zlib/FP16/INT8 + crc32), BlockManager (RAM/compressed-RAM/
  SSD-POSIX-per-block-file with header+crc32+optional fsync / dropped-
  recomputable, byte accounting, coarse-mutex thread safety), CostModel
  (EMA s/byte, s/token), AdaptiveController (greedy min predicted
  restore-cost/byte under budget, min-residency hysteresis, lossless-first,
  decision CSV log), C ABI (`src/capi.cpp`) for Python driver.
- Fixed compile errors: missing `<cstdint>` in pressure.hpp; macOS
  `vm_page_size` is not a function here → `getpagesize()`.
- Tests: `build/mosaic_tests` → **68 passed, 0 failed** (hw detection
  AVX2+F16C+FMA true, AVX-512 false, memcpy ~6.7 GB/s; codecs incl. corrupt
  rejection; SSD crc corruption rejected; write-failure injection keeps
  block in RAM; controller enforces budget; 4-thread hammer consistent).
- Vendored Torchless into `vendor/torchless/` (upstream untouched) with the
  single additive patch: 5 KV accessor functions at end of `q8_gemv.c` +
  ctypes bindings + `Fwd.kcache_array/vcache_array` (README_PATCH.md).
  CMake builds `libq8.dylib` (target `torchless_lib`, in ALL).
- `benchmarks/baseline_check.py`: oracle-vs-native argmax **12/12**;
  all 7 policies token-exact (12/12) on switch round-trip. First signal:
  recompute restore 0.378s vs SSD 0.007s vs RAM 0.002s (~30-token prefix);
  zlib KV 2.62 MB vs raw 2.81 MB (barely compresses FP32 KV).
- Pilot workload-shift (prompt-repeat 8) found 2 harness bugs, FIXED:
  (a) seq1 never prefilled on first switch (match1=0 all policies);
  (b) recompute callback re-replayed prefix per block (634s, 1.19M tokens)
  → incremental scratch-ctx extension (one pass per prefix). Re-pilot
  (repeat 2, gen16): all policies match 16+16/32; static_recompute
  makespan 13.3s vs ram_only 3.15s (restore 10.3s dominates).
- Literature subagents completed: research/LITERATURE_REVIEW.md (889 lines,
  27 works), RELATED_WORK_MATRIX.md, EXPERIMENT_DESIGN.md (C1–C10
  pre-registered). Novelty assessment written: broad combination NOT novel
  (KVPR/MTDS/EVICPRESS/Stream2LLM/RDKV); defensible gap = continuously
  re-measured per-block CPU-only controller + measured crossover structure.
- Full workload-shift run launched (5 repeats × 7 policies, gen32,
  quantum8, prompts 278/242 tok): benchmarks/results/workload_shift_run.log
- Docs: BUILD/USAGE/TESTING/BENCHMARKING/ARCHITECTURE_DIAGRAM, README.md,
  research/PAPER_DRAFT.md (numbers TBD from raw results only).

## Iteration 3 — Experiments, controller v2, release gates (2026-12-12)
- Exp H v1 (5 repeats × 7 policies, prompts 278/242 tok, gen32, quantum8,
  tight budget 30%): medians excl-prefill — ram 1.214, int8 1.349, fp16 1.434,
  adaptive 4.131, ssd 3.738, zlib 5.916, recompute 36.048. All 64/64 exact.
  C1 vs lossless-compliant SSD = 1.105 FAIL. Diagnosis: enforce_budget
  rescanned all candidates per demotion (place_s 2.44s vs ssd 1.73s).
- Controller v2: single-pass ranking + RAW encode fast path (no logic change
  to scoring). Tests still 68/68. Exp H v2 identical protocol: adaptive
  3.334 vs ssd 4.149 (0.80×, C1 PASS lossless-compliant), int8 1.700 (1.96×
  faster than adaptive — C1 FAIL vs lossy-compliant, reported as such).
  Decisions: adaptive chose ssd_raw exclusively (lossless mode); recompute
  correctly never cheapest. Driver ground-truth replay tokens fed: 1,656/run.
- Exp G crossover (iters=3, L=64..1024): replay/SSD ratio 73–101×, NO
  crossover; replay 9.8–16.9 ms/tok; SSD write+fsync 8.7 ns/B, read 0.57 ns/B.
- Ablations (gen16, 2 reps): block 8→64 adaptive 1.684→0.882s (beats ssd at
  all sizes); budget 15%→100% adaptive 1.479→0.840s. All token-exact.
- Gates: fresh build_fresh 68/68 PASS; ASan+UBSan build-asan 68/68 PASS.
  AES cpuid bug (leaf1 vs leaf7 ECX) fixed, verified aes:true.
  Cleaned regenerable caches: build/exp_ssd (984 MB), build_fresh, build-asan.
- Docs finalized: BENCHMARK_RESULTS.md (C1–C8 verdicts), PAPER_DRAFT.md
  (results filled), PROJECT_STATUS checklist all achievable items checked,
  KNOWN_ISSUES +7..10 (fsync bundling/C4, counter caveat, C7 partial, C8
  unverified, 135M-only). Mission complete; remaining items = future work.

## Iteration 4 — Remediation Phase 1-2 (2026-12-12)
- Read FINAL_RESEARCH_AUDIT.md + EXPERIMENT_DESIGN.md (476 lines, preregistration)
  + BENCHMARK_RESULTS.md in full. Created EXPERIMENT_REMEDIATION_PLAN.md with
  exact preregistered configs/metrics/thresholds for A/B/C/E/F/G/H/I/J,
  bootstrap (§5.2), PPL (§4.3), and documented deviations/blocked cells.
- Phase 2 bootstrap C1 (benchmarks/bootstrap_c1.py -> results/bootstrap_c1.json):
  paired-block bootstrap ratio-of-medians, 10k resamples, seed 20261212.
  v2 adaptive/SSD: ratio 0.8036, paired 95% CI [0.6457, 0.9518] upper<1.00 ->
  formal C1 median+CI legs PASS (n=5 discreteness caveat; Wilcoxon exact
  two-sided p=0.0625 is the n=5 floor). v1 CI [1.0465,1.2092] fails as expected.
  vs INT8 CI [1.75,2.18] — lossy comparison fails as previously reported.
- C++ instrumentation: decision-compute (ranking) time recorded separately
  (TierStats.decision_compute_*, capi stats JSON) for C4 measurement.
  Rebuild + tests: 68/68 pass.
- Driver: tiered active decode (materialize-prefix per step, honest window
  zeroing on demote), per-token timestamps, ssd_nocache option. Smoke-verified:
  adaptive/static_ssd/static_int8/static_zlib all 24/24 token-exact vs RAM,
  adaptive accounted peak == budget (4.25MB at 30%).
- Dataset for PPL: Gutenberg #1342 downloaded (sha256 81300b79...), tokenization
  with documented out-of-vocab paragraph skipping (2271 ids available).

## Iteration 5 — Remediation Phase 3 PPL + queue launch (2026-12-12)
- Exp F/C7 perplexity (benchmarks/exp_f_ppl.py, Gutenberg #1342 sha 81300b79...,
  2048 eval ids sha 7399bf8f..., paragraph-skip preprocessing documented):
  RAM PPL 645.0343; INT8 646.1364 (Δ+0.171% PASS leg) argmax-vs-RAM 242/256
  (94.5% <98% FAIL leg) -> C7 FAIL, INT8 = lossy degraded (honest negative).
  FP16 Δ+0.519% argmax-vs-RAM 246/256 (also fails). Zlib/SSD Δ0.000% exact.
  First JSON (174315) used wrong argmax comparator (vs truth); superseded by
  175541 (vs RAM trace per §1.2) — both retained, neither deleted.
- Launched sequential remediation queue (benchmarks/run_remediation_queue.sh):
  exp_j -> exp_e -> exp_g2 -> exp_abc B -> exp_abc A -> exp_i -> exp_abc C ->
  exp_h2 low -> exp_h2 shift. Logs in benchmarks/results/exp_*_run.log.
- Docs: BENCHMARK_RESULTS corrected (L64 cell 0.009138, restore ~90.2%,
  bootstrap + PPL sections added); PAPER_DRAFT §2 written, §7/§8 completed,
  C1 bootstrap + C7 verdict inserted, per-step tax labelled hypothesis.

## Iteration 6 — Visualization Engine Wave 1 (2026-12-12)
- Built research/figures/: mosaicfig package (style/data/stats/export),
  FIGURE_STYLE_GUIDE.md, per-figure scripts, make_figures.py, qa_check.py.
- Loaders assert internal consistency (CSV==JSON medians, token-exactness,
  bootstrap agreement <1e-9) before plotting; benchmarks/results/ read-only
  (sha256-verified in QA). Excluded unfinished artifacts: exp_a_* (running),
  exp_g2_* (save crash), exp_f_ppl_174315 (superseded comparator).
- Generated fig01 overview, fig02 H, fig03 controller (+Exp B/J), fig04
  compression/C7, fig05 crossover (no-crossover), fig06 bootstrap/ablations,
  fig07 Exp E, arch_{system,lifecycle,controller,pipeline}; PDF+SVG+PNG600dpi
  each + JSON manifests; contact sheets; FIGURE_INDEX.md; FIGURE_QA_REPORT.md
  (automated 11/11 PASS incl. source-hash match; visual verdicts appended).
- Remediation queue untouched (zsh pid 16301 + Exp A pid 20869 throughout;
  no benchmark script/config/result modified). Paper integration deferred
  per Wave-1 scope (no PAPER_DRAFT changes in this iteration).
- Blocked (recorded in FIGURE_INDEX.md): G2 rerun panels, A/C/I/H2 figures
  (queue running), H TTFT/ITL (not recorded), 1.7B (not run).

## Iteration 7 — Figure 1 redesign (SVG-native) + architecture rebuild
- User rejected Wave-1 fig01 overview (generic boxes, collisions, results card).
  Diagnosis: research/figures/DESIGN_DIAGNOSIS_fig01.md. Old version preserved
  in research/figures/before/ (+ scripts/retired/), removed from final/.
- Evaluated tooling: no graphviz/rsvg/inkscape locally; installed CairoSVG 2.9.1
  (homebrew libcairo present) -> hand-authored SVG via mosaicfig/svgkit.py is
  source of truth, CairoSVG makes vector PDF + 600-DPI PNG deterministically.
- New Fig 1 (fig01_architecture): zoned Decode/Core/Hierarchy composition,
  decision diamond, elbow-routed solid/data + dashed control/feedback arrows,
  no results content. Caption: research/figures/fig01_caption.md. Inspected
  renders iteratively (fixed bg transparency, draw-order snapshot arrow,
  missing-glyph arrows, drop-arrow routing).
- Rebuilt arch_{system,lifecycle,controller,pipeline} SVG-native; reviewed
  fig02-07 renders (fig03 legend/annotation fixes). Before/after comparison
  in contact_sheets/before_after_fig01.png. FIGURE_INDEX/QA updated
  (automated QA still 11/11 PASS incl. new manifests).
- Queue untouched (Exp A pid 20869 + queue shell 16301 throughout; results
  read-only, hash-verified). Paper integration of new Fig 1 pending Wave 2.

## Iteration 8 — Figure readability/integrity compliance pass (2026-12-12)
- Applied ADDITIONAL REQUIREMENTS (Geometric Silence) to all Wave-1 figures:
  removed in-figure explanatory footnotes (arch_* -> manifests), shortened
  annotations (fig05), converted fig04B truncated bars -> points, fixed fig03
  annotation/legend collisions. Re-inspected all renders at publication size.
- Added data_availability classification to every manifest + FIGURE_INDEX.md
  (Fig5 PARTIAL G2-pending; Exp I DATA MISSING after crash in exp_i_run.log —
  restore failure, no artifacts; Exp A DATA AVAILABLE, figure pending Wave-2;
  Exp C still running, files never read). Style guide addendum recorded.
- Regenerated all figures (make_figures.py), QA 11/11 PASS incl. hash match.
  Queue untouched (shell pid 16301; C-phase python active throughout).

## Iteration 9 — Figure 1 + architecture reference-style rebuild (SVG-native v3)
- User rejected svgkit1 diagrams (generic boxes). Diagnosis preserved
  (DESIGN_DIAGNOSIS_fig01.md); v1/v2 versions preserved in before/.
- Evaluated tooling: no graphviz/rsvg/inkscape; installed CairoSVG 2.9.1
  (homebrew libcairo) — hand-authored SVG (mosaicfig/svg2.py, inline text
  attrs incl. Helvetica/Arial, warm #F7F5F0 canvas, block grids rx=3,
  circular controller ring, state pills) is source of truth -> vector PDF +
  600-DPI PNG. Blank-text bug (CSS blocks dropped by CairoSVG) fixed by
  explicit inline attributes on every <text>; verified in rendered PNGs.
- Rebuilt fig01_architecture + arch_{system,lifecycle,controller,pipeline};
  iterated 3 renders (bg/draw-order/glyph/routing fixes). Truthful labels:
  no LZ4 (implementation zlib/FP16/INT8), DROPPED = drop-for-recompute.
- Caption rewritten (fig01_caption.md); style guide identity updated to
  reference standard; index/QA updated; before/after v3 comparison saved.
  QA automated 11/11 PASS. Queue untouched (shell 16301; Exp C running).
  Data figures fig02-07 unchanged this iteration (previously inspected).

## Iteration 10 — Frontier-lab visual analysis + alt text (2026-12-12)
- Deep analysis of OpenAI / Anthropic / DeepMind / Distill / systems-venue
  visual production (live page inspection) written to
  research/figures/FRONTIER_VISUAL_ANALYSIS.md: design systems, caption
  discipline, direct labeling, image pipelines, dual review, anti-patterns,
  and a MOSAIC gap map (alt text, hero-art separation, dark variants).
- Applied the clearest lesson: descriptive alt_text added to all 11 figure
  manifests (values computed from source CSVs; add_alt_texts.py). QA 11/11 PASS.
- Queue untouched (shell pid 16301; Exp C active, its files never read).

## Iteration 11 — Dark variant + cover art (frontier-lab parity demo)
- fig01_architecture_dark: documented sentinel color-map transform of the
  Fig 1 SVG -> CairoSVG PDF/PNG (geometry identical, palette dark-adapted).
- fig00_cover_art: decorative hero artwork (block-grid motif + ring arcs +
  wordmark, no data) for paper/blog landing; manifest-labelled COVER ART.
- Both inspected as rendered PNGs (dark chaining bug found+fixed via
  sentinels). Index/QA updated; queue untouched (shell pid 16301).

## Iteration 12 — Blog-reference restyle of ALL figures (user feedback)
- User rejected prior diagrams vs their LLM Inference Blog card style
  (assets/thumbs/*.svg inspected: warm paper #FAF9F5, greige blocks, single
  clay #B0532F accent, hairline arrows, tracked micro-labels, payoff phrases).
- Rebuilt with svg3 kit (inline text attrs only): fig00 cover (blog grammar),
  fig01 v4 (greige tiers, clay control ring), fig01_dark (sentinel color map
  to warm charcoal), arch_* v3. Data figs fig02-07 palette-swapped via
  style.py constants (greige/clay/ink on paper) + rerun.
- Inspected every rendered PNG; fixed payoff/curve collision, lifecycle
  label clipping, fig02B legend. QA 13/13 PASS. Queue untouched (pid 16301).

## Iteration 13 — Minimalist data-figure rebuild (fig04-07 + fig02/03 polish)
- User rejected data figures vs frontier-lab references (TowardsAI effort
  chart + Anthropic research figures inspected live). Rebuilt fig02-07 in
  minimalist paper style: letters-only heads, direct labels (no legends
  except below-axis dot rows), human units (us/ms), big numerals, hairline
  axes, faint grid only. Fixed in-iteration: fig03 annotation/legend,
  fig04B bars->points, fig06 cluster/threshold labels, fig07 end-label
  collisions + D pair labels, fig02 x-label merging (daggers to caption).
- Inspected every rendered PNG; QA 13/13 PASS. Queue untouched
  (shell pid 16301; Exp C/H2 files never read while writing).

## Iteration 14 — Autonomous completion (2026-12-12)
- H2-low/shift complete; G2 rerun complete; Exp I corrected rerun complete
  (C10 PASS 0.753x). TSan/fresh/ASan rebuilds 68/68. Paper completed
  (17 sections + PDF), independent audit rounds 1-2 done (7 PASS/1 PARTIAL->fixed).
  Verdict: RESEARCH COMPLETE — PUBLICATION READINESS NOT ESTABLISHED.
  See research/FINAL_COMPLETION_REPORT.md.

## Iteration 15 — Authorized private push (2026-12-12)
- Pre-push gates all PASS: origin exact, PRIVATE confirmed, tag->144094b,
  checksums 180/180, secrets scan clean (417 tracked files).
- Pushed main (144094b), research/v1.1-improvements (e13cc3d), tag mosaic-v1.0.
  Post-push ls-remote exact match; visibility PRIVATE re-confirmed.
  No GitHub Release created; nothing published. Record:
  research/GITHUB_PUSH_VERIFICATION.md (pushed as a084f22 on v1.1 branch).
