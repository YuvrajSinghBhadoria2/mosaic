# MOSAIC — Complete Issue Register (forensic audit)

Severities: P0 fundamental correctness/data-integrity · P1 memory-safety/crash ·
P2 functional defect/misleading · P3 perf/scalability · P4 evidence/repro ·
P5 enhancement. Statuses per audit rules. No source fixes made during audit.

## AUD-01 — Corrupt SSD header kills process (P1, REPRODUCED)
- Component: `src/block_manager.cpp:ssd_read` (:507 `out.resize(h.payload_bytes)` unchecked; no try/catch in capi).
- Evidence: crafted header payload_bytes=2^40 → subprocess exit 137 (OOM-killed), no RESULT. Expected: clean `false`.
- Root cause: payload length trusted from unvalidated header; CRC covers payload only, header not checksummed.
- Impact: any corrupt/truncated-at-header file crashes host process instead of failing one block.
- Fix direction (not applied): validate payload_bytes against file size + sane cap before resize; wrap C ABI in try/catch; checksum header.
- Regression test: header-corruption cases in C++ suite. Status: REPRODUCED.

## AUD-02 — SSD header fields never validated; no restart recovery (P2, REPRODUCED)
- `ssd_write` hardcodes `h.codec=0` (:452); `ssd_read` ignores seq/layer/token/kv_dim/codec. Repro: codec=99 → get=1 equal=True. Restart repro: new manager blocks=0, orphan .bin persists, data unreachable.
- Impact: persistence is same-process only; files stranded/leaked across runs; silent metadata drift undetectable.
- Fix: write real codec, validate all header fields on read, optional directory scan/adopt API. Status: REPRODUCED.

## AUD-03 — Driver `_demoted` cache invariant not maintained by switch path (P2, SUSPECTED)
- `python/mosaic_driver.py`: `place_block` maintains `_demoted`; `place_dormant` (switch path) does not; `materialize_prefix` fast-path trusts it (:363). Mixed switch→tiered usage in one Session could skip restore of demoted blocks (silent zero-KV decode). Current experiments use one mode per Session (safe by discipline, fragile by construction).
- Fix direction: recompute demoted set from `_meta` in decode_tiered entry, or assert mode exclusivity. Needs mixed-mode reproduction test. Status: SUSPECTED (code-traced, not reproduced).

## AUD-04 — Two `LlamaCppBackend` classes (P2, CONFIRMED by inspection)
- `python/backend_adapter.py:124` stub (raises) vs `python/llamacpp_backend.py` real. Same name; `benchmarks/smoke_adapter.py` tests the stub. Import confusion hazard for consumers.
- Fix: rename stub to `LlamaCppBackendStub` or remove with deprecation note. Status: CONFIRMED.

## AUD-05 — No exception boundary at C ABI (P1→P2 via AUD-01, CONFIRMED)
- All `vector` resizes in manager/capi unguarded; `std::bad_alloc`/`length_error` cross `extern "C"` → terminate. Audit repro AUD-01 is one instance.
- Fix: try/catch(...) → 0/false at every capi entry. Status: CONFIRMED (mechanism), instance REPRODUCED.

## AUD-06 — Unguarded ssd_used_ subtraction (P3, SUSPECTED)
- `demote_to_ssd:261` lacks the underflow guard used at :235/:277/:381. Impact only if accounting drifts first. Status: SUSPECTED.

## AUD-07 — `charge_locked` SSD no-op self-assign (P4, CONFIRMED)
- `block_manager.cpp:72` `b.meta.ssd_bytes = b.meta.ssd_bytes` (comment says set at write). Harmless today (callers set explicitly) but misleading. Status: CONFIRMED.

## AUD-08 — `recompute_range` spends callback before alignment check; unlocked `recompute_fn_` read (P3, CONFIRMED/SUSPECTED)
- Alignment validated at :354 after callback at :344 (wasted replay). `recompute_fn_` read at :340 without lock while `set_recompute_fn` locks — race only if reconfigured concurrently. Split status: waste CONFIRMED, race SUSPECTED.

## AUD-09 — Linux page size hardcoded 4096 (P3, CONFIRMED)
- `src/pressure.cpp:32`. Wrong on ARM64 Linux (16K/64K pages) → pressure ratios mis-scaled. Fix: sysconf(_SC_PAGESIZE). Status: CONFIRMED (inspection).

## AUD-10 — Orchestrator subprocess has no timeout (P3, CONFIRMED)
- `benchmarks/orchestrator.py` `run_one` uses bare `subprocess.run` — a hung experiment hangs the queue forever. Fix: timeout param + kill. Status: CONFIRMED.

## AUD-11 — Explorer regeneration not byte-stable (P4, REPRODUCED)
- `build_explorer.py` embeds output mtime in header; regen diffs committed `index.html` (2 lines). Fix: deterministic timestamp (git commit date or omit). Status: REPRODUCED.

## AUD-12 — Silent geometry defaults in C ABI (P4, CONFIRMED)
- `mosaic_create` substitutes kv_dim=192/n_layers=30/tpb=16 for <=0 args (capi.cpp:34-36) — caller bugs become silent wrong-geometry managers. Fix: fail create on invalid. Status: CONFIRMED.

## AUD-13 — Dead code / latent OOB in stats (P4, CONFIRMED)
- `mosaic_sync_costs` computes p50/p95 then discards (:165-172); candidate-loop `DecisionRecord rec` built then discarded (cost_model.cpp:69-111); `stats_json` indexes `by_tier[t]` with unguarded tier cast (:207). Status: CONFIRMED (inspection).

## AUD-14 — INT8 decode scale unvalidated (P3, SUSPECTED)
- `codec_decode` INT8 trusts per-row scale float (NaN/Inf/huge → garbage out). SSD path CRC-protected; COMPRESSED_RAM in-memory corruption undetected. Fix: finite/range check scale. Status: SUSPECTED.

## AUD-15 — Empty `note_sequence_access` hook (P5, CONFIRMED)
- cost_model.cpp:41 no-op (documented refinement point). Harmless but dead API. Status: CONFIRMED.

## AUD-16 — PressureMonitor has no consumer (P4, CONFIRMED)
- `pressure_ratio()` used only in tests/hw_probe; controller/driver never consume OS pressure (budgets are caller-set). Docs implying pressure-adaptive control overstate integration. Status: CONFIRMED.

## AUD-17 — AVX2 requirement not gated in driver (P2, SUSPECTED)
- Torchless kernel built `-mavx2 -mf16c -mfma`; `hw_probe` exists but `Session` never checks → SIGILL on pre-AVX2 machines instead of clean error. Untestable here (AVX2 machine). Status: SUSPECTED.

## AUD-18 — C ABI buffer-size contract unenforced (P3, CONFIRMED)
- `mosaic_get_block` writes token_count*kv_dim floats into caller buffers with no capacity argument; Python callers discipline themselves via meta/len bookkeeping. A wrong-size caller buffer = heap overflow. Fix: capacity param or token_count echo validation. Status: CONFIRMED (contract inspection).

## AUD-19 — Test gaps (P4, CONFIRMED)
- No header-corruption/truncation tests (AUD-01/02 escape), no restart-recovery test (feature absent), property test RAW-only happy path, concurrency distinct-blocks only, no C ABI invalid-arg tests, no mixed-mode driver test (AUD-03), no n_seq_max>2, no valgrind/fuzz harness. Status: CONFIRMED.

## Addendum (loop iteration 2, 2026-12-13): AUD-03 reproduction attempt
Executed mixed-mode repro (Torchless Session, subprocess): switch_to(static_ssd)
away+back before any generation, then step_generated/decode_tiered.
Result: first token diverges (94 vs baseline 85); priming one generated
token before switching makes it token-exact (16/16). Root cause is NOT the
_demoted cache (tiered_ramonly diverged identically; _demoted size 0 both
paths) — see AUD-20. AUD-03 cache-invariant hazard remains SUSPECTED
(code-traced, not triggered), downgraded likelihood.

## AUD-20 — Stale logits after restore when pending is None (P2, REPRODUCED)
- Component: `python/mosaic_driver.py` `restore()` + `step_generated()`.
- Description: restore() resets ctx and writes KV blocks but does not refresh
  the logits buffer. If a sequence is switched away and back before its first
  `step_generated` (pending=None), the next token is argmax of the *other*
  sequence's stale logits — silently wrong tokens. Harness avoided it by
  always generating >=1 token before switching (pending persists per-seq).
- Reproduction: /private/tmp/audit_aud03{,b,c} scripts (this audit):
  unprimed mixed first token 94 != baseline 85; primed == baseline 16/16.
- Expected: first post-restore token from restored sequence's own logits.
- Fix direction (not applied): restore() re-steps last token at pos-1 to
  refresh logits (idempotent overwrite), or primes pending from restored KV.
- Regression test: switch-before-first-generation round-trip token match.
- Status: REPRODUCED (2026-12-13 loop iteration 2).

## Addendum (loop iteration 3, 2026-12-13): static analysis pass
Ran `clang++ --analyze` (Apple clang 21) over all 6 core .cpp files:
- capi.cpp:169-171 dead stores dec_p50/p95/mean in sync_costs — corroborates AUD-13.
- compression.cpp:111 core.NullDereference warning — DISPOSITIONED FALSE
  POSITIVE by execution: scratch harness confirms codec_encode(INT8,nullptr,4,192)
  returns false (guard at compression.cpp:81); empty-input INT8 returns true
  with no dereference. No new issue opened.
- No other analyzer findings in block_manager/cost_model/hwinfo/pressure.

## AUD-21 — Hardcoded absolute model paths in benchmark scripts (P4, CONFIRMED)
- Component: benchmarks/*.py (demo_llamacpp, exp_17b_*, exp_llama_sweep,
  exp_multiseq, exp_policies, exp_reclamation default, exp_reps10).
- Evidence: grep "/Users/apple" — 10+ sites; only mosaic_driver.py honors
  MOSAIC_MODEL env. Fresh-clone reproduction elsewhere requires editing
  scripts. Mitigated in V3 by --model flags on key scripts (exp_reclamation
  `--model`, faults env override); remaining scripts still hardcode.
- Status: CONFIRMED (inspection). Fix: env/arg everywhere. (Recorded in
  audit iteration 6; no source change per audit rules.)

## Addendum (loop iteration 6): benchmark pattern sweep
- No shell=True / os.system / eval / exec in runtime or benchmark Python.
  Single subprocess.run(curl) in exp_f_ppl.py:37 (list args, check=True,
  fixed URL) — acceptable pattern, noted.
- Randomized-order claims VERIFIED in code: exp_abc.py Random(1000/2000/
  3000).shuffle per rep; exp_workload_shift.py Random(12345).
- Remaining disclosed limit now closed for runtime surface; historical
  exp_* scripts assessed by pattern sweep + artifact audits (rounds 1-10),
  not full line-reads — accepted residual limit, stated in final report.
