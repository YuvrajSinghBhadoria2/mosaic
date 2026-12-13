# MOSAIC — Complete Codebase Inventory (forensic audit, 2026-12-13)

Method: `git ls-files` on audit branch head `3ce1dc5` (research/mosaic-v3).
537 tracked files. This inventory lists *source* files; data/figure/doc
artifacts summarized by class. Every C++/Python source file was read.

## Totals
| Kind | Count |
|---|---|
| Tracked files | 537 |
| C++ sources (.cpp) | 8 (+tests/tools) |
| C sources (.c) | 3 (vendored kernel + 2 micro-tests) |
| Headers (.hpp/.h) | 7 |
| Python (.py) | 87 |
| Markdown | 84 |
| CSV raw results | 138 |
| JSON artifacts/manifests | 82 |
| Logs | 28 |
| PNG/SVG/PDF figures | 38/28/24 |
| Shell scripts | 1 |

## Core implementation (read in full)
| File | Lines | Responsibility | Tests | Verified |
|---|---|---|---|---|
| `src/block_manager.cpp` | 523 | BlockManager: tiers, accounting, SSD IO (tmp+rename+CRC), recompute glue | C++ suite | tests+audits |
| `src/capi.cpp` | 247 | C ABI: create/put/get/move/enforce/observe/stats JSON | via driver+smoke | yes |
| `src/compression.cpp` | 162 | RAW/ZLIB/FP16/INT8 codecs, crc32 | C++ suite | yes |
| `src/cost_model.cpp` | 156 | EMA CostModel + AdaptiveController::enforce_budget (single-pass ranking) | C++ suite | yes |
| `src/hwinfo.cpp` | 156 | CPU/RAM/cpuid/sysctl probe | suite (smoke-level) | partial |
| `src/pressure.cpp` | 66 | macOS VM stats / Linux /proc/meminfo heuristic | range check only | macOS only |
| `include/mosaic/*.hpp,capi.h` (7) | 577 | Types/config/API contracts | — | read |
| `tools/hw_probe.cpp` | 17 | CLI hardware probe | manual | yes |

## Python runtime/integration (read in full)
| File | Lines | Role | Status |
|---|---|---|---|
| `python/mosaic_driver.py` | 507 | Torchless Session: snapshot/restore/switch/tiered decode, recompute replay | INTEGRATED (v1/v1.1 evidence) |
| `python/llamacpp_backend.py` | 321 | ctypes llama.cpp backend: decode, KV copy, reclaim, RSS-free; multi-seq V3 | INTEGRATED (V2/V2.1/V3 evidence) |
| `python/backend_adapter.py` | 148 | Backend ABC + TorchlessBackend (real) + **stub LlamaCppBackend (v1.1, raises)** | stub superseded; name collision (AUD-04) |

## Vendored / patched third-party
| Path | Role |
|---|---|
| `vendor/torchless/kernels/q8_gemv.c` (1360 ln) | AVX2 GEMV kernel + 5 additive KV accessors (:1350-1360, verified) |
| `vendor/torchless/{model,engine,ops,tokenizer,gguf}.py`, `kernels/q8lib.py` | Torchless runtime (verbatim per README_PATCH.md) |
| `research/llamacpp_kv_accessor.patch` (462 ln) | llama.cpp patch: copy_out/in, mmap buft, reclaim (byte-identical to built tree per round-8/9/10 audits) |
| llama.cpp tree @76f186d | NOT in repo (external checkout ~/open-discovery); patch is the in-repo artifact |

## Tests
- `tests/test_main.cpp` (307 ln): dependency-free runner; 136 checks counted as CHECK invocations incl. property loop. Coverage: hwinfo smoke, pressure range, codecs (exact/bounds/corrupt-zlib), RAM/SSD/comp/drop round-trips, payload-corruption CRC, write-fail injection, orphan-.tmp cleanup, RAW property model (200 ops), mock recompute wiring, controller budget, 4-thread distinct-block hammer, cost-model first-obs. Gaps in §issue register.
- `benchmarks/test_reclamation_faults.py`: 6 fault checks (2 platforms).
- `benchmarks/smoke_adapter.py`: adapter+stats smoke.
- Sanitizers: ASan/UBSan + TSan builds in `build-v3asan|tsan` (136/136 clean, auditor-rerun).

## Benchmarks/experiments (87 py incl. figures/explorer)
- Preregistered suite: `exp_abc`, `exp_workload_shift`, `exp_h2`, `exp_crossover/g2`, `exp_d`, `exp_e_ssd`, `exp_f_ppl/selective{,2}`, `exp_i_conc`, `exp_j_mape`, `analysis_c8v{2,3}`, `bootstrap_c1` — historical evidence generators (frozen outputs in `benchmarks/results/`, 138 CSV + 82 JSON).
- V2/V3: `demo_llamacpp`, `exp_llama_sweep`, `exp_reclamation`, `exp_multiseq`, `exp_policies`, `exp_reps10`, `exp_17b_*`, probes, `micro_*_test.c`.
- Platform: `orchestrator.py` (239 ln: list/dry-run/run/resume/validate/report + evidence-hash guard), `gen_tiny_gguf.py`.
- Figures: `research/figures/scripts/` (fig00–fig15 + mosaicfig kit + qa_check), `research/explorer/` (generator + generated HTML).

## Build/CI
- `CMakeLists.txt` (PIC on, sanitizers option, torchless kernel target), 2 workflows: deterministic CI (build+136 tests+validate; green on Linux runner) + `linux-reclaim.yml` (dispatch + path-push trigger; patched-llama runtime job).
- `benchmarks/run_remediation_queue.sh` (historical queue script).

## Generated artifacts (not source)
`build*/` (gitignored), `libmosaic.dylib` (gitignored), `research/explorer/index.html` (generated, committed — drifts on regen, AUD-11), `research/figures/final/*` + manifests, `benchmarks/results/*` (append-only evidence), `__pycache__`.

## Documentation (84 md)
README, docs/ (BUILD/USAGE/TESTING/BENCHMARKING/ARCHITECTURE/HARDWARE/REPO_AUDIT), research/ reports per version (V1, V1_1, V2_*, V3_*), audits rounds 1–10 (`V1_1_INDEPENDENT_AUDIT.md` append-only), trackers. Frozen: PAPER_DRAFT.md/.pdf, V1_RELEASE_*.

## Addendum (loop iteration 4): vendored Torchless diff verification
Diffed every vendored file against pristine upstream ~/open-discovery/torchless:
- gguf.py, tokenizer.py, model.py, engine.py, ops.py: byte-identical.
- kernels/q8_gemv.c: additions only (18 lines appended at EOF: 5 accessors
  with bounds checks; zero modified/deleted upstream lines).
- kernels/q8lib.py: additions only (ctypes bindings + Fwd view helpers).
README_PATCH "additive only" claim: VERIFIED. Caveat: kcache_array views are
caller-shaped (cap passed by caller) — wrong cap would create OOB numpy view;
driver always passes self.cap (discipline, not enforcement; see AUD-18 class).
