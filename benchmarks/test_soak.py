"""MOSAIC 2.0 Step 4b: soak test (leak/corruption over sustained mixed load).

Starts python/mosaic_server.py (pool 4, threads 1) and runs 160 requests:
anon adaptive/unmanaged cycling 4 prompts + sticky same-prompt turns for
sessions s0..s3 (exercises per-turn handle create/destroy), closing and
recreating sticky sessions every 40 requests. Verifies:
 1. every response token-exact vs its prompt's unmanaged baseline
 2. no error responses / timeouts
 3. server RSS growth bounded (last sampled - first sampled < 400 MB)
 4. after closing all sticky sessions pinned_sessions == []
 5. graceful /shutdown exit 0
Writes benchmarks/results/soak_test_<ts>.json. Manual run:
  python3 benchmarks/test_soak.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18108
BASE = f"http://127.0.0.1:{PORT}"
NREQ = 160

TOPICS = [
    "The history of the railway began in the early nineteenth century, when steam locomotives carried passengers between industrial towns. ",
    "It is a truth universally acknowledged, that a single man in possession of a good fortune must be in want of a wife. ",
    "The ocean depths remain largely unexplored, and new species are discovered by deep-sea expeditions every year. ",
    "Mountain weather changes rapidly, and climbers must watch the clouds gathering over the highest peaks. ",
]
PROMPTS = [t * 4 for t in TOPICS]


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
    log = open("/tmp/mosaic_soak_test.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(PORT), "--pool", "4", "--threads", "1"],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"model": MODEL, "n_requests": NREQ, "checks": {}}
    try:
        for _ in range(120):
            try:
                h = get("/health", timeout=5)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up; see /tmp/mosaic_soak_test.log")
        print("health:", h, flush=True)

        def completion(prompt, arm, session_id=None, sticky=False):
            body = {"prompt": prompt, "arm": arm, "max_tokens": 16}
            if session_id is not None:
                body["session_id"] = session_id
            if sticky:
                body["sticky"] = True
            return post("/completion", body)

        baselines = [completion(p, "unmanaged")["tokens"] for p in PROMPTS]
        print("baselines done", flush=True)

        errors, mismatches, rss_series = 0, 0, []
        t_start = time.perf_counter()
        for i in range(NREQ):
            pidx = i % 4
            kind = i % 4
            try:
                if kind == 0:
                    r = completion(PROMPTS[pidx], "adaptive", session_id=f"s{pidx}", sticky=True)
                elif kind == 1:
                    r = completion(PROMPTS[pidx], "adaptive")
                elif kind == 2:
                    r = completion(PROMPTS[pidx], "unmanaged")
                else:
                    r = completion(PROMPTS[pidx], "adaptive", session_id=f"s{pidx}", sticky=True)
            except Exception as e:
                errors += 1
                print(f"req {i}: EXCEPTION {e}", flush=True)
                continue
            if "error" in r:
                errors += 1
                print(f"req {i}: ERROR RESPONSE {r}", flush=True)
                continue
            if r.get("tokens") != baselines[pidx]:
                mismatches += 1
                print(f"req {i}: MISMATCH kind={kind} prompt={pidx}", flush=True)
            if i % 20 == 0 or i == NREQ - 1:
                rss_series.append({"req": i, "rss_mb": rss_mb(proc.pid)})
            if (i + 1) % 40 == 0:  # churn: close all sticky, they recreate next cycle
                for s in range(4):
                    post("/session/close", {"session_id": f"s{s}"})
                print(f"closed sticky sessions after req {i}", flush=True)
        wall = time.perf_counter() - t_start
        for s in range(4):
            post("/session/close", {"session_id": f"s{s}"})
        m = get("/metrics")
        results["checks"] = {"errors": errors, "mismatches": mismatches,
                             "wall_s": round(wall, 1), "rss_series": rss_series,
                             "requests_total": m.get("requests_total"),
                             "pinned_after_close": m.get("pinned_sessions"),
                             "server_rss_peak_mb": m.get("server_rss_peak_mb")}
        growth = (rss_series[-1]["rss_mb"] - rss_series[1]["rss_mb"]
                  if len(rss_series) > 2 and rss_series[-1]["rss_mb"] and rss_series[1]["rss_mb"] else None)
        results["checks"]["rss_growth_mb_after_warmup"] = growth
        print(f"soak done: errors={errors} mismatches={mismatches} wall={wall:.1f}s rss_growth={growth}", flush=True)
        assert errors == 0, f"{errors} error responses/exceptions during soak"
        assert mismatches == 0, f"{mismatches} token mismatches during soak"
        assert m.get("pinned_sessions") == [], f"pins leaked: {m.get('pinned_sessions')}"
        assert growth is not None and growth < 400, f"RSS growth too large: {growth} MB"
        assert (m.get("requests_total") or 0) >= NREQ, m.get("requests_total")

        post("/shutdown", {}, timeout=30)
        rc = proc.wait(timeout=90)
        results["shutdown_exit_code"] = rc
        assert rc == 0, f"server did not exit cleanly (rc={rc})"
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=15)
            except Exception: proc.kill()
        log.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = ROOT / "benchmarks" / "results" / f"soak_test_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nALL SOAK CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
