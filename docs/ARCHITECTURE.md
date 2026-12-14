# MOSAIC — Architecture (v1, Phase 0–6 target)

## Principle
MOSAIC is a memory-orchestration layer around a verified CPU decode kernel.
It owns KV-cache BLOCKS (not raw pointers in the kernel) and decides, per
block, where the block lives: RAM, compressed RAM, SSD, or dropped-with-
recompute. The kernel (vendored Torchless) executes attention over a
materialized flat KV window; MOSAIC guarantees required blocks are
materialized before each kernel step and snapshots them after.

## Components

```
Python driver (tools/driver.py, benchmarks/*.py)
  │  decode steps, sequence switching, token ids, measurements (wall time)
  ▼ ctypes C ABI
libmosaic (C++17 core)
  ├── BlockManager      blocks, lifecycle, refcount, accounting, LRU ticks
  ├── RamTier           resident blocks, budget, eviction candidates
  ├── CompressionTier   codecs: Raw | Zlib(lossless) | FP16 | Int8Quant(lossy)
  ├── SsdTier           POSIX pwrite/pread files, header+crc32, fsync opt-in
  ├── RecomputeEngine   token-id retention + replay callback → KV blocks
  ├── CostModel         EMA-calibrated action costs (s), prediction errors
  ├── AdaptiveController policy: argmin predicted cost s.t. budget+quality,
  │                      hysteresis, min-residency, safe fallback=RAM/SSD
  ├── PressureMonitor   macOS host_statistics / Linux /proc/meminfo
  └── HwInfo            cpuid+sysctl feature detection, calibration hooks
  ▼ callbacks (replay) / buffers
Vendored Torchless libq8 (patched: KV accessors only)
  q8_forward / q8_forward_batch over materialized [layers][cap][kv_dim]
```

## Block model
Block id = (seq_id, layer, block_index); payload = K,V fp32
[tokens_in_block][kv_dim] each. Default block = 16 tokens.
States: RAM, COMPRESSED_RAM(codec), SSD, DROPPED_RECOMPUTABLE, (transient
MATERIALIZING). Token ids per sequence retained always (counted in RAM
accounting; ~4 B/token — negligible but honest).

## Costs (all seconds; see DECISIONS D4)
- C_ram_restore ≈ memcpy bytes / measured GB/s (≈0 relative — retained)
- C_ssd = write_time(bytes) + read_time(bytes) + fsync penalty if enabled
- C_compress_now / C_decompress = codec EMA s/byte × bytes
- C_recompute(seq, upto_pos) = replay_s_per_token × tokens (calibrated;
  regenerates ALL layers for the prefix — shared across that seq's blocks)
- C_retain_hold = 0 latency, but consumes budget → handled as constraint:
  controller must free (budget − used) bytes by choosing non-RAM placements
  with min predicted restore cost, weighted by P(reuse soon).
Objective: minimize expected restore latency subject to RAM budget and per-
sequence quality constraint (lossy codecs allowed only where policy permits;
default: lossy only for dormant blocks, and reported).

## Controller (v1 analytical, calibrated online)
On switch-out / over accounted budget (OS pressure sampled/logged only, see README): rank blocks by (predicted restore cost
increase if demoted) vs bytes freed → demote cheapest-loss blocks first
(greedy knapsack-lite). Reuse prediction: EMA of inter-access interval per
sequence + "active this step" flag. Hysteresis: demote only if predicted
saving > 15% and block residency ticks > min_residency. Every decision logs
{predicted per-action costs, chosen, reason, actual later} to CSV.
Fallbacks: unknown costs → SSD (safe, lossless) ; corrupt SSD block →
recompute if tokens retained else hard error (never silent garbage).

## Threading / safety
BlockManager coarse mutex (v1); blocks are immutable once sealed (a block is
written exactly once when its token range completes; decode appends go to the
open tail block in the kernel window only). Refcount guards materialization.
All tier I/O checks return codes; corruption detected via crc32.
Sanitizer build option in CMake (ASan/UBSan) for tests.

## What MOSAIC does NOT do
No weight quantization research (Torchless formats fixed), no GPU, no
chatbot/RAG/serving API, no kernel module. Single-process, single-node.
