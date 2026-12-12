# MOSAIC — diagrams (text form; render with any Mermaid viewer)

```mermaid
flowchart LR
    subgraph PY["Python driver (benchmarks/*.py)"]
        D[mosaic_driver.Session]
    end
    subgraph CORE["libmosaic (C++17)"]
        BM[BlockManager<br/>accounting · lifecycle · refcount]
        CT[CostModel<br/>EMA rates s/byte, s/token]
        AC[AdaptiveController<br/>budget enforcement · hysteresis]
        T_MOD{"tiers"}
        RAM[RAM]
        CRAM[Compressed RAM<br/>Raw·Zlib·FP16·INT8]
        SSD[SSD POSIX<br/>header+crc32]
        DROP[Dropped<br/>valid-prefix recompute]
        PM[PressureMonitor<br/>macOS VM stats]
        HW[HwInfo cpuid/sysctl]
        BM --- T_MOD
        T_MOD --- RAM & CRAM & SSD & DROP
        AC --> BM
        CT --> AC
        PM --> AC
    end
    subgraph KERN["Vendored Torchless libq8 (patched)"]
        FWD[q8_forward / q8_forward_batch<br/>flat FP32 KV window]
        SCR[scratch ctx<br/>prefix replay]
    end
    D -->|ctypes C ABI| BM
    D -->|decode steps| FWD
    DROP -.->|replay callback| SCR
    SCR --> DROP
    D -->|snapshot / restore| FWD
```

Sequence switching (per switch):
```
active seq A in ctx window
  → snapshot A blocks into MOSAIC (RAM)            [snapshot_s]
  → policy places A dormant blocks under budget    [place_s]
      ram_only: keep · static_*: all→tier · adaptive: enforce_budget()
  → restore B blocks into reset ctx window         [restore_s]
      RAM copy · decompress · SSD read+crc · replay(B prefix)
  → prefill B if first visit; decode quantum; repeat
```
