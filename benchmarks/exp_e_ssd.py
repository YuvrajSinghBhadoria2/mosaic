"""Exp E — SSD access patterns on APFS (preregistered §2-E, §4.2 tiers).

Factors: tier {warm, direct-ish (F_NOCACHE), cold-ish (fresh fsync'd file +
F_NOCACHE read)} x access {sequential, random} x layout {single-file pread,
file-per-block} x block-bytes {16,64,256 tok-equiv fp32 KV}.
Content: real captured KV bytes from a 1024-token SmolLM2-135M decode.
Reps: warm/direct >=10 (§5.2), cold-ish >=5 fresh files.
Metrics: per-read latency p50/p95, effective MB/s, bytes read.
macOS honesty (§4.2): F_NOCACHE labelled "direct-ish" (no O_DIRECT on macOS);
cold-ish never claimed as true-cold (no cache eviction without sudo purge).
Outputs benchmarks/results/exp_e_*.{csv,json} (new).
"""
from __future__ import annotations
import csv, fcntl, hashlib, json, os, pathlib, random, statistics, sys, time
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python")
import numpy as np
from mosaic_driver import Session, tokenize, MODEL_135M
from exp_workload_shift import PARA_A

RESULTS = pathlib.Path("benchmarks/results"); RESULTS.mkdir(parents=True, exist_ok=True)
WORK = pathlib.Path("build/exp_e_data"); WORK.mkdir(parents=True, exist_ok=True)
F_NOCACHE = 48  # macOS fcntl request (see <sys/fcntl.h>)


def capture_kv_bytes(n_tokens=1024):
    ids = tokenize(MODEL_135M, PARA_A * 16)[:n_tokens]
    s = Session(MODEL_135M, cap=4096, threads=4, tokens_per_block=16,
                ssd_dir="build/exp_ssd/exp_e_capture")
    try:
        s.new_sequence(0, ids)
        s.prefill(0)
        parts = []
        for l in range(s.n_layers):
            parts.append(s.fwd.kcache_array(l, s.cap, s.kv_dim)[:n_tokens].copy().tobytes())
            parts.append(s.fwd.vcache_array(l, s.cap, s.kv_dim)[:n_tokens].copy().tobytes())
        return b"".join(parts)
    finally:
        s.close()


def write_file(path, data: bytes):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        mv = memoryview(data)
        off = 0
        while off < len(data):
            off += os.pwrite(fd, mv[off:], off)
        os.fsync(fd)
    finally:
        os.close(fd)


def read_blocks_single(path, block_sizes, order, nocache, rng):
    fd = os.open(str(path), os.O_RDONLY)
    if nocache:
        fcntl.fcntl(fd, F_NOCACHE, 1)
    lat = []
    offs = []
    o = 0
    for bs in block_sizes:
        offs.append((o, bs)); o += bs
    seq = list(range(len(offs)))
    if order == "random":
        rng.shuffle(seq)
    total = 0
    for i in seq:
        off, bs = offs[i]
        t0 = time.perf_counter()
        buf = os.pread(fd, bs, off)
        lat.append(time.perf_counter() - t0)
        total += len(buf)
        assert len(buf) == bs
    os.close(fd)
    return lat, total


def read_blocks_perfile(paths, order, nocache, rng):
    lat = []
    seq = list(range(len(paths)))
    if order == "random":
        rng.shuffle(seq)
    total = 0
    for i in seq:
        fd = os.open(str(paths[i]), os.O_RDONLY)
        if nocache:
            fcntl.fcntl(fd, F_NOCACHE, 1)
        size = os.fstat(fd).st_size
        t0 = time.perf_counter()
        buf = os.pread(fd, size, 0)
        lat.append(time.perf_counter() - t0)
        total += len(buf)
        os.close(fd)
    return lat, total


def pct(v, q):
    s = sorted(v)
    return s[min(len(s) - 1, int(q * len(s)))]


def main():
    kv = capture_kv_bytes(1024)
    kv_sha = hashlib.sha256(kv).hexdigest()
    print(f"captured KV bytes: {len(kv)} sha256={kv_sha[:16]}...")
    rows = []
    rng = random.Random(777)
    for tok_equiv in (16, 64, 256):
        block_bytes = tok_equiv * 46080
        nblocks = len(kv) // block_bytes
        blocks = [kv[i * block_bytes:(i + 1) * block_bytes] for i in range(nblocks)]
        single = WORK / f"single_{tok_equiv}.bin"
        write_file(single, b"".join(blocks))
        perdir = WORK / f"perblock_{tok_equiv}"
        perdir.mkdir(exist_ok=True)
        perpaths = []
        for i, b in enumerate(blocks):
            p = perdir / f"b{i:04d}.bin"
            write_file(p, b)
            perpaths.append(p)
        block_sizes = [len(b) for b in blocks]
        for tier in ("warm", "direct", "coldish"):
            for layout in ("single", "perblock"):
                for access in ("sequential", "random"):
                    reps = 5 if tier == "coldish" else 10
                    all_lat = []
                    total_bytes = 0
                    for rep in range(reps):
                        if tier == "coldish":
                            # fresh fsync'd copy each rep, read once with F_NOCACHE
                            if layout == "single":
                                tmp = WORK / f"cold_single_{tok_equiv}_{rep}.bin"
                                write_file(tmp, b"".join(blocks))
                                lat, tot = read_blocks_single(tmp, block_sizes, access, True, rng)
                                tmp.unlink()
                            else:
                                # fresh fsync'd copies (never previously read), F_NOCACHE read
                                tmpdir = WORK / f"cold_perblock_{tok_equiv}_{rep}"
                                tmpdir.mkdir(exist_ok=True)
                                tmppaths = []
                                for i, b in enumerate(blocks):
                                    p = tmpdir / f"b{i:04d}.bin"
                                    write_file(p, b)
                                    tmppaths.append(p)
                                lat, tot = read_blocks_perfile(tmppaths, access, True, rng)
                        elif tier == "direct":
                            if layout == "single":
                                lat, tot = read_blocks_single(single, block_sizes, access, True, rng)
                            else:
                                lat, tot = read_blocks_perfile(perpaths, access, True, rng)
                        else:  # warm: second read timed (first read warms)
                            if layout == "single":
                                read_blocks_single(single, block_sizes, access, False, rng)
                                lat, tot = read_blocks_single(single, block_sizes, access, False, rng)
                            else:
                                read_blocks_perfile(perpaths, access, False, rng)
                                lat, tot = read_blocks_perfile(perpaths, access, False, rng)
                        all_lat.extend(lat)
                        total_bytes = tot
                    row = {
                        "block_tok_equiv": tok_equiv, "block_bytes": block_bytes,
                        "tier": tier, "layout": layout, "access": access,
                        "reps": reps, "n_reads": len(all_lat),
                        "bytes_per_sweep": total_bytes,
                        "p50_ms": pct(all_lat, 0.50) * 1e3,
                        "p95_ms": pct(all_lat, 0.95) * 1e3,
                        "mean_ms": statistics.mean(all_lat) * 1e3,
                        "effective_mbps": total_bytes * reps / sum(all_lat) / 1e6,
                    }
                    rows.append(row)
                    print(f"tok={tok_equiv} {tier:8s} {layout:9s} {access:11s} "
                          f"p50={row['p50_ms']:.3f}ms p95={row['p95_ms']:.3f}ms {row['effective_mbps']:.0f}MB/s")
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS / f"exp_e_{ts}.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    out = {"experiment": "E SSD access patterns (warm/direct-ish F_NOCACHE/cold-ish)",
           "kv_bytes_sha256": kv_sha, "kv_bytes": len(kv), "seed": 777,
           "note": "cold-ish = fresh fsync'd file + F_NOCACHE single read; no purge/eviction claim (§4.2)",
           "rows": rows}
    (RESULTS / f"exp_e_{ts}.json").write_text(json.dumps(out, indent=2))
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
