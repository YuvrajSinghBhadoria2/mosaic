# MOSAIC V2.1 — Runtime Memory Reclamation Validation

## Verdict: PASS (scoped)
Real llama.cpp inference demonstrates measurable reduction of actual process
resident memory attributable to KV-cache page release, followed by exact
restoration and token-identical continued inference — across 2 independent
runs × 3 cycles × 2 policies. Scope limits in §7.

## 1. Lifecycle trace (source-verified)
llama.cpp `llama_kv_cache` allocates ONE ggml buffer per buffer-type group
(`ctxs_bufs.emplace`, "kv cache" ≈90 MiB @ n_ctx=2048 in earlier logs) holding
per-layer K/V tensors `[kv_dim, kv_size, n_stream=1]`. Cells are metadata
(`llama_kv_cells` pos→cell per seq) pointing into that single allocation.
Stock consequence: **individual blocks cannot be freed** — freeing requires
releasing pages of the one big buffer. `llama_memory_seq_rm` only drops cell
metadata; buffer RSS never returns. MADV_FREE was measured next.

## 2. Mechanism experiments (standalone, this macOS 26.7.3 x86_64)
- 200 MB malloc touched → resident 205 MB. `madvise(MADV_FREE)`: resident
  **205 MB → 205 MB (no drop)** — pages purgeable but still attributed on an
  idle system. MADV_FREE alone FAILS the decisive condition here.
- Same buffer via `mmap`: `munmap` of 120 MB → resident **205 → 82 MB**
  (immediate); `mmap(MAP_FIXED)` remap restores VA, writes land normally.
Evidence files: benchmarks/micro_madvise_test.c (+results/micro_madvise_output.txt),
benchmarks/micro_munmap_test.c (+results/micro_munmap_output.txt) — rerun outputs
captured verbatim. Conclusion: genuine reclamation requires an mmap-backed KV buffer whose
pages we own outright — implemented as a custom ggml buffer type (HBM-style
pattern) in the patch, selected by `MOSAIC_KV_MMAP=1` + CPU buffer type.

## 3. Implementation (patch extension, 459-line total patch)
- `CPU_MOSAIC_MMAP` buffer type: mmap alloc (page-rounded), munmap free
  (holes refilled anonymously first so whole-range munmap always succeeds).
- `llama_kv_reclaim(ctx, seq, il, p0, n, kv_dim)`: resolves pos→cells,
  requires dim0-contiguous layout (`ne[0]==kv_dim`), F32, mmap buft;
  page-rounds the byte span **inward** (partial edge pages stay resident;
  measured RSS delta / munmapped = 0.999–1.000 across cycles), munmaps,
  records holes. Idempotent (overlap → 0 new bytes). Returns bytes or -1.
- `llama_kv_copy_in` remaps holes (`MAP_FIXED` anon) before writing, so
  restore is transparent and byte-exact (fault test T6).
- Contract: reclaim/restore only **between decode steps** (single-threaded
  inference in this validation; no concurrent decode during reclaim).
  Decoding with reclaimed-unrestored KV faults (T4) — misuse is loud, not silent.
- Page math (135M): kv_dim=192, TPB=16 tokens → 16×768 B = 12 288 B = 3 pages
  per (layer, block) per tensor; inward rounding releases ≥2 pages/block.

## 4. Decisive experiment (benchmarks/exp_reclamation.py)
135M Q8_0, prompt 4096 tok (batched prefill), KV total 188.7 MB, TPB=16,
greedy, threads=4. Arms A unmanaged / B demote-no-reclaim (control) /
C demote+reclaim oldest 65% / D adaptive (real enforce_budget @35%)+reclaim.
RSS = mach TASK_VM_INFO resident_size + phys_footprint at phase boundaries
(+ru_maxrss peak; arms share one process sequentially, so absolutes carry
allocator history — **within-arm phase deltas are the decisive metric**).

Run 2 (authoritative; run 1 identical deltas, its `kv_total_mb` field had a
×30 formula bug — errata, artifact retained untouched):
| Arm | Cycle | Resident: demote→reclaim | Δ resident | Δ footprint | munmapped | restore |
|---|---|---|---|---|---|---|
| B | 0 | flat (no reclaim) | ~0 | ~0 | — | flat |
| C | 0/1/2 | 744.4→681.9 MB | **−62.5 MB** | −62.5 MB | 65.6 MB | 744.6 MB |
| D | 0/1/2 | 684.5→567.6 MB | **−117.0 MB** | −117.0 MB | 122.7 MB | 684.6 MB |
Tokens: A=B=C=D exact (32/32 greedy). Demote 0.06–3.6 s (SSD writes dominate
in C), reclaim 0.07–0.19 s, restore 0.44–1.43 s. Fig14 visualizes phases.
Caveat: libmosaic snapshot buffers inflate RSS ~180 MB during snapshot and
malloc arenas retain part afterwards (visible in B absolutes) — disclosed,
does not affect demote→reclaim deltas.

## 5. Fault tests (benchmarks/test_reclamation_faults.py, 6/6 PASS)
T1 corrupt SSD byte → get_block rejects (CRC), restore aborts loudly.
T2 reclaim unwritten range → −1. T3 double-reclaim → second releases 0.
T4 decode with unrestored KV (subprocess) → SIGSEGV (misuse detected by OS;
contract documented). T5 reclaim on non-mmap backend → −1. T6 restore after
reclaim byte-exact (`np.array_equal` K and V).
Caught during validation: env `MOSAIC_KV_MMAP` is process-global — backend
now sets/unsets it per instance; T5 originally failed, fix verified.

## 6. Reproduce
    # apply patch to llama.cpp @76f186d, CPU-only build (see MOSAIC_V2_REPRODUCTION_GUIDE.md)
    python3 benchmarks/exp_reclamation.py
    python3 benchmarks/test_reclamation_faults.py
    python3 research/figures/scripts/fig14_reclamation.py
Artifacts: benchmarks/results/exp_reclamation_20261213_141909.json (run2),
exp_reclamation_20261213_141440.json (run1), test_reclamation_faults_*.json.

## 7. Classification & limits
**PASS** for: macOS x86_64, unified KV cache, F32 KV, dim0 layout, single
sequence, between-decode-steps contract. **NOT TESTED**: Linux runtime
(POSIX mmap/munmap semantics expected identical; no Linux benchmark run),
ARM (page size 16K — math adapts via sysconf, untested), ISWA/recurrent
caches (reclaim returns unsupported), transposed-storage layouts (refused),
concurrent decode during reclaim (contract excludes), multi-sequence.
Generalization beyond 135M at 4096 tokens: mechanism is size-generic;
1.7B reclamation run not executed (135M decisive; stated, not implied).
