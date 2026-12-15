"""Integration test: MOSAIC HTTP server over patched libllama (Option B slice).

Starts python/mosaic_server.py (pool=2) and verifies over real HTTP:
 1. unmanaged baseline generation
 2. managed SSD-adam: token-exact vs baseline (byte-exact restore claim)
 3. managed adaptive (tight budget): token-exact vs baseline, demotions>0
 4. two genuinely concurrent requests (distinct prompts/sessions):
    both token-exact vs their sequential baselines AND wall-clock overlap
 5. sequential reuse after concurrency (pool reset correctness)
 6. graceful /shutdown: process exits 0 (native cleanup evidence)
Writes benchmarks/results/llama_server_test_<ts>.json. Skips (exit 0) if
libllama/model are unavailable. NOT a unit test — run manually:
  python3 benchmarks/test_llama_server.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18099
BASE = f"http://127.0.0.1:{PORT}"

PROMPT_A = ("The history of the railway began in the early nineteenth century, when steam "
            "locomotives first carried passengers between industrial towns in northern England. ")
PROMPT_B = ("It is a truth universally acknowledged, that a single man in possession of a good "
            "fortune, must be in want of a wife. However little known the feelings or views of "
            "such a man may be on his first entering a neighbourhood, this truth is so well fixed ") * 3


def post(path, obj, timeout=600):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path, timeout=30):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())


def rss_mb(pid):
    try:
        out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True).strip()
        return round(int(out) / 1024, 1)
    except Exception:
        return None


def main():
    if not (pathlib.Path(MODEL).exists() and LIB.exists()):
        print(f"SKIP: model={MODEL} exists={pathlib.Path(MODEL).exists()} libllama exists={LIB.exists()}")
        return 0
    env = dict(os.environ, MOSAIC_MODEL=MODEL)
    log = open("/tmp/mosaic_server_test.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(PORT), "--pool", "2", "--threads", "2"],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"model": MODEL, "checks": {}}
    try:
        for _ in range(120):
            try:
                h = get("/health", timeout=5)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up; see /tmp/mosaic_server_test.log")
        results["health"] = h
        print("health:", h, flush=True)

        def completion(prompt, arm, max_tokens=24):
            t0 = time.perf_counter()
            r = post("/completion", {"prompt": prompt, "arm": arm, "max_tokens": max_tokens})
            return r, time.perf_counter() - t0

        # 1-3 sequential exactness
        base_a, t_base_a = completion(PROMPT_A * 30, "unmanaged")
        assert "error" not in base_a, base_a
        for arm in ("ssd", "adaptive"):
            r, wall = completion(PROMPT_A * 30, arm)
            assert "error" not in r, r
            ok = r["tokens"] == base_a["tokens"]
            results["checks"][f"sequential_{arm}"] = {"token_exact": ok, "wall_s": round(wall, 2),
                                                      "demoted": r.get("demoted"), "eviction": r.get("eviction"),
                                                      "ssd_written": r.get("ssd_bytes_written"), "ssd_read": r.get("ssd_bytes_read"),
                                                      "phases_s": r.get("phases_s")}
            print(f"sequential {arm}: exact={ok} wall={wall:.1f}s demoted={r.get('demoted')} eviction={r.get('eviction')}", flush=True)
            assert ok, f"{arm} arm not token-exact vs baseline"
            assert r.get("demoted", 0) > 0, f"{arm} arm demoted nothing (offload path not exercised)"

        # baseline B + sequential managed-B timing (correct overlap denominator)
        base_b, t_base_b = completion(PROMPT_B, "unmanaged")
        seq_bm, t_seq_bm = completion(PROMPT_B, "adaptive")
        assert seq_bm.get("tokens") == base_b["tokens"], "sequential adaptive B not token-exact"
        t_seq_am = results["checks"]["sequential_adaptive"]["wall_s"]
        assert "error" not in base_b, base_b
        out = {}

        def worker(name, prompt, arm):
            try:
                out[name] = completion(prompt, arm)
            except Exception as e:
                out[name] = ({"error": str(e)}, -1)

        t0 = time.perf_counter()
        ths = [threading.Thread(target=worker, args=("A", PROMPT_A * 30, "adaptive")),
               threading.Thread(target=worker, args=("B", PROMPT_B, "adaptive"))]
        for t in ths: t.start()
        for t in ths: t.join()
        conc_wall = time.perf_counter() - t0
        ra, _ = out["A"]; rb, _ = out["B"]
        assert "error" not in ra and "error" not in rb, out
        exact_a = ra["tokens"] == base_a["tokens"]
        exact_b = rb["tokens"] == base_b["tokens"]
        seq_sum = t_seq_am + t_seq_bm
        overlap = conc_wall < 0.92 * seq_sum
        results["checks"]["concurrent"] = {"A_exact": exact_a, "B_exact": exact_b,
                                           "concurrent_wall_s": round(conc_wall, 2),
                                           "sequential_sum_s": round(seq_sum, 2),
                                           "overlap_ratio": round(conc_wall / seq_sum, 3) if seq_sum else None,
                                           "genuine_overlap": bool(overlap),
                                           "A_demoted": ra.get("demoted"), "B_demoted": rb.get("demoted")}
        print(f"concurrent: A_exact={exact_a} B_exact={exact_b} wall={conc_wall:.1f}s vs seq_sum={seq_sum:.1f}s overlap={overlap}", flush=True)
        assert exact_a and exact_b, "concurrent results not token-exact (cross-session contamination?)"
        assert overlap, "no wall-clock overlap: requests did not run concurrently"

        # sequential reuse on pooled backends (reset correctness)
        r3, wall3 = completion(PROMPT_A * 30, "adaptive")
        ok3 = r3.get("tokens") == base_a["tokens"]
        results["checks"]["reuse_after_concurrent"] = {"token_exact": ok3, "wall_s": round(wall3, 2)}
        print(f"reuse: exact={ok3}", flush=True)
        assert ok3, "pooled backend reuse corrupted (reset broken)"

        results["rss_mb_during"] = rss_mb(proc.pid)
        # graceful shutdown -> exit code 0 is the native-cleanup evidence
        post("/shutdown", {}, timeout=30)
        rc = proc.wait(timeout=60)
        results["shutdown_exit_code"] = rc
        print(f"shutdown exit={rc}", flush=True)
        assert rc == 0, f"server did not exit cleanly (rc={rc})"
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=15)
            except Exception: proc.kill()
        log.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = ROOT / "benchmarks" / "results" / f"llama_server_test_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nALL CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
