# MOSAIC — Actual System Architecture (reconstructed from source)

Legend: **[A]** implemented+integrated+verified · **[B]** implemented, not/or
partially integrated · **[C]** implemented, insufficiently verified ·
**[D]** prototype/experimental · **[E]** documentation-only · **[F]** not implemented.

## Components & execution paths

### Brains: libmosaic (C++17, `src/`)
`BlockManager` (coarse mutex, all ops) owns blocks keyed (seq,layer,blk):
RAM `vector<float>` / COMPRESSED_RAM `vector<uint8_t> blob` / SSD file
(header+payload, CRC32, tmp+rename) / DROPPED (tokens retained only).
Accounting invariant `ram_used_ == Σ ram_bytes` maintained incrementally
(demote/promote/erase paths adjust; one unguarded subtraction — AUD-06).
`CostModel`: EMA s/byte rates (ssd r/w, decompress, recompute s/tok),
calibrated from manager stats deltas via `mosaic_sync_costs` + driver
`mosaic_observe_*`. `AdaptiveController::enforce_budget` (v2): single-pass
candidate ranking by predicted restore-cost/byte-freed, hysteresis via
min-residency ticks, decision log; ranking time recorded separately (C4).
`PressureMonitor` (macOS verified; Linux /proc heuristic) and `HwInfo`
(cpuid/sysctl/sysconf) exist but **no controller input path consumes
`PressureMonitor`** in current code (driver enforces accounted budgets;
OS pressure is probe-level only) — **[B]**.

### Backend 1: Torchless driver (`python/mosaic_driver.py`) [A]
Session holds active Fwd window. Switch: `snapshot_active` (erase+put per
block) → `place_dormant` (static move or `enforce_budget`) → `restore`
(memcpy into fresh window). Tiered decode: `place_block` per completed
block + `materialize_prefix` restore-before-step (with `_demoted` cache —
AUD-03). Recompute: scratch-Fwd prefix replay via C callback, driver-side
incremental cache. This path produced all v1.0/v1.1 evidence.

### Backend 2: llama.cpp (`python/llamacpp_backend.py` + patch) [A scoped]
ctypes over patched libllama: by-value params structs, explicit ggml
backend-path preload, batched prefill, per-token decode. Patch adds:
`llama_kv_copy_out/in` (pos→cell via `seq_pos_get`, stream-aware views,
orientation-generic stride copy, F32+rank≤2+kv_dim guards) and
`llama_kv_reclaim` over a custom mmap ggml buffer type (munmap page ranges,
hole registry, remap-on-copy_in). Multi-seq (n_seq_max≥2) copy/reclaim
validated by isolation experiment. Recompute tier on llama.cpp: **[F]**
(no seq_rm+replay path implemented).

```mermaid
flowchart TB
  subgraph PY["Python drivers"]
    D1["mosaic_driver.Session (Torchless)"]
    D2["LlamaCppBackend (ctypes)"]
    BA["backend_adapter.Backend ABC<br/>TorchlessBackend real; stub LlamaCpp raises"]
  end
  subgraph CORE["libmosaic C++"]
    BM["BlockManager<br/>RAM/COMP/SSD/DROPPED + CRC + accounting"]
    CM["CostModel EMA"]
    CT["AdaptiveController enforce_budget"]
    SSD[("blk_*.bin<br/>tmp+rename+fsync")]
  end
  subgraph TC["Torchless (vendored)"]
    K1["q8_gemv.c + 5 KV accessors"]
  end
  subgraph LC["llama.cpp @76f186d + MOSAIC patch"]
    K2["llama_kv_copy_out/in<br/>llama_kv_reclaim (munmap)"]
    MM["CPU_MOSAIC_MMAP buft<br/>hole registry"]
  end
  D1 -->|C ABI| BM
  D1 --> K1
  D2 -->|ctypes| K2
  D2 -->|C ABI| BM
  CT --> BM
  BM --> SSD
  K2 --> MM
  BA -.-> D1
```

## Lifecycle (llama.cpp managed path, the V2.1/V3 path)
1. Init: env `MOSAIC_KV_MMAP` set/unset per instance → ctx creation picks
   mmap buft for CPU KV buffers (else malloc buft; reclaim then refuses).
2. Prefill (batched, positions per-seq) → cells registered in `v_cells`.
3. Snapshot: `copy_out` per (layer,blk,seq) → `mosaic_put_block` (RAM).
4. Demote: static move or real `enforce_budget` (cost-ranked) → SSD/comp.
5. Reclaim (optional): `llama_kv_reclaim` munmaps page-rounded spans;
   holes recorded. RSS drops measured (macOS + Linux).
6. Restore: `mosaic_get_block` → `copy_in` (remaps holes first) → bytes exact.
7. Continue decode. Cleanup: `mosaic_destroy` (SSD .bin files **remain** —
   no restart recovery, AUD-02); llama ctx/model freed via `llama_free`.

Torchless lifecycle mirrors this with window zeroing as eviction analogue
(zeroed slots are *simulated* free RAM — the manager's accounted bytes are
real, the Torchless process RSS does not drop; only llama.cpp path reclaims
OS memory). This distinction is documented in code (`materialize_prefix`
docstring) and must not be conflated (see CLAIM_VERIFICATION).

## Synchronization & ownership
- libmosaic: single coarse mutex; all public ops lock. Recompute callback
  invoked WITHOUT lock in `recompute_range` [C] / WITH lock in `get_block`
  DROPPED path (callback re-enters Python → potential lock delay, no deadlock
  observed; Python callback does not call back into libmosaic).
- llama.cpp backend: single-threaded decode contract; reclaim/restore only
  between decode calls (documented; violation = crash by design).
- CUDA/GPU: none. Threads: ggml threadpool for compute; MOSAIC ops serialized.

## Feature classification summary
| Capability | Class |
|---|---|
| Block manager tiers+accounting | A |
| Codecs RAW/ZLIB/FP16/INT8 | A (INT8 quality FAIL C7 preserved) |
| SSD persistence (same-process) | A |
| SSD restart recovery | F (orphans stranded, AUD-02) |
| Adaptive controller (online, both backends) | A |
| Policy replay harness (offline) | D (research tool; cost_adaptive = heuristic stand-in) |
| Torchless recompute replay | A |
| llama.cpp KV copy/restore | A (scoped: unified, F32, dim0, ≤2 seq tested) |
| llama.cpp munmap reclamation | A (scoped as above; Linux+macOS measured) |
| llama.cpp recompute | F |
| Multi-seq interleaved isolation | A scoped (2 seqs) |
| Concurrent decode threads | F (serialized by contract) |
| PressureMonitor→controller feedback | B (probe exists, no consumer) |
| Oracle policy | D (offline bound only) |
| Explorer live section | D (recorded artifacts, labelled) |
