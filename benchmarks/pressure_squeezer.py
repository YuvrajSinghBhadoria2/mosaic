"""External RAM pressure squeezer (live-pressure demo).

Allocates/touches memory in 128MB chunks to reach a target controlled via a
target file (MB, one number). Writes status JSON periodically. Hard cap via
--max-mb (default 6144 of 16GB total — never approach OOM-kill territory).
Honest mechanism: this creates genuine OS-level RSS/pressure from ANOTHER
process; MOSAIC's accounted budget is coupled by the server's /pressure
endpoint (level -> budget fraction), matching MOSAIC's design (demotion is
budget-driven; OS pressure is sampled/logged).

Usage: python3 benchmarks/pressure_squeezer.py [--max-mb 6144]
Control: echo 3072 > build/exp_ssd/pressure_target_mb.txt
"""
from __future__ import annotations
import argparse, json, pathlib, resource, time

CHUNK = 128 * 1024 * 1024
TARGET_FILE = pathlib.Path("build/exp_ssd/pressure_target_mb.txt")
STATUS_FILE = pathlib.Path("build/exp_ssd/pressure_status.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-mb", type=int, default=6144)
    args = ap.parse_args()
    TARGET_FILE.parent.mkdir(parents=True, exist_ok=True)
    chunks: list[bytearray] = []
    print(f"squeezer start pid={__import__('os').getpid()} cap={args.max_mb}MB", flush=True)
    try:
        while True:
            try:
                target_mb = int(TARGET_FILE.read_text().strip())
            except Exception:
                target_mb = 0
            target_mb = max(0, min(target_mb, args.max_mb))
            cur_mb = len(chunks) * CHUNK // (1024 * 1024)
            if cur_mb < target_mb:
                b = bytearray(CHUNK)
                b[0] = 1; b[-1] = 1  # fault pages in
                chunks.append(b)
            elif cur_mb > target_mb:
                chunks.pop()
            if int(time.time()) % 1 == 0:
                STATUS_FILE.write_text(json.dumps({
                    "alloc_mb": len(chunks) * CHUNK // (1024 * 1024),
                    "target_mb": target_mb,
                    "rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1),
                }))
            time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        chunks.clear()


if __name__ == "__main__":
    main()
