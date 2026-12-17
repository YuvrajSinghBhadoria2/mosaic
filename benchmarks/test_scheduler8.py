"""MOSAIC 2.0 Step 1 exit test: 8-session scheduler proof (Option B server).

Starts python/mosaic_server.py (--pool 8 --threads 1) and verifies:
 1. eight distinct sequential unmanaged baselines
 2. eight sequential adaptive completions token-exact vs own baseline
 3. eight GENUINELY concurrent adaptive requests (distinct sessions/prompts):
    every output token-exact vs its OWN baseline (cross-session isolation),
    outputs pairwise distinct, and wall-clock overlap vs sequential sum
 4. pooled reuse after concurrency: token-exact (reset correctness)
 5. graceful /shutdown exit 0; peak RSS recorded
Writes benchmarks/results/scheduler8_test_<ts>.json. Manual run:
  python3 benchmarks/test_scheduler8.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18101
BASE = f"http://127.0.0.1:{PORT}"
NSESSIONS = 8

TOPICS = [
    "The history of the railway began in the early nineteenth century, when steam locomotives carried passengers between industrial towns. ",
    "It is a truth universally acknowledged, that a single man in possession of a good fortune must be in want of a wife. ",
    "The ocean depths remain largely unexplored, and new species are discovered by deep-sea expeditions every year. ",
    "Mountain weather changes rapidly, and climbers must watch the clouds gathering over the highest peaks. ",
    "The city council announced a new plan to plant trees along every major street before the summer season begins. ",
    "In the garden behind the old house, roses bloomed beside a stone path that led down to the river. ",
    "Scientists measured the river flow for a decade before concluding that the dam would change the valley forever. ",
    "The orchestra rehearsed the symphony all afternoon, refining each movement until the hall fell silent. ",
]
PROMPTS = [t * 12 for t in TOPICS]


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
    log = open("/tmp/mosaic_scheduler8.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(PORT), "--pool", str(NSESSIONS), "--threads", "1",
                             "--total-ram-budget-mb", "32", "--psi-budget"],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"model": MODEL, "n_sessions": NSESSIONS, "checks": {}}
    try:
        for _ in range(180):
            try:
                h = get("/health", timeout=5)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up; see /tmp/mosaic_scheduler8.log")
        results["health"] = h
        print("health:", h, flush=True)
        assert h.get("pool_size") == NSESSIONS, f"pool_size={h.get('pool_size')} != {NSESSIONS}"

        def completion(prompt, arm, max_tokens=16, session_id=None):
            t0 = time.perf_counter()
            body = {"prompt": prompt, "arm": arm, "max_tokens": max_tokens}
            if session_id is not None:
                body["session_id"] = session_id
            r = post("/completion", body)
            assert "error" not in r, r
            return r, time.perf_counter() - t0

        # sequential baselines + sequential adaptive (overlap denominator)
        baselines, seq_walls = [], []
        for i, p in enumerate(PROMPTS):
            r, _ = completion(p, "unmanaged")
            baselines.append(r["tokens"])
        for i, p in enumerate(PROMPTS):
            r, wall = completion(p, "adaptive")
            ok = r["tokens"] == baselines[i]
            seq_walls.append(wall)
            results["checks"][f"seq_{i}"] = {"token_exact": ok, "wall_s": round(wall, 2), "demoted": r.get("demoted")}
            assert ok, f"sequential session {i} not token-exact"
        seq_sum = sum(seq_walls)
        print(f"sequential adaptive: 8/8 exact, sum={seq_sum:.1f}s", flush=True)

        # 8 genuinely concurrent adaptive requests
        out = {}
        def worker(i):
            try:
                out[i] = completion(PROMPTS[i], "adaptive", session_id=f"s{i}")
            except Exception as e:
                out[i] = ({"error": str(e)}, -1)

        t0 = time.perf_counter()
        ths = [threading.Thread(target=worker, args=(i,)) for i in range(NSESSIONS)]
        for t in ths: t.start()
        for t in ths: t.join()
        conc_wall = time.perf_counter() - t0
        exact = [out[i][0].get("tokens") == baselines[i] for i in range(NSESSIONS)]
        demoted = [out[i][0].get("demoted") for i in range(NSESSIONS)]
        distinct = len({tuple(out[i][0].get("tokens") or ()) for i in range(NSESSIONS)}) == NSESSIONS
        overlap = conc_wall < 0.92 * seq_sum
        budgets = [out[i][0].get("budget_bytes") for i in range(NSESSIONS)]
        cap_ok = (all(b is not None and b <= 32_000_000 // NSESSIONS for b in budgets)
                  and any(b == 32_000_000 // NSESSIONS for b in budgets))  # binding fixed share 4 MB
        results["checks"]["concurrent8"] = {
            "all_exact": all(exact), "exact_per_session": exact,
            "demoted_per_session": demoted, "budget_bytes_per_session": budgets,
            "per_session_cap_ok": bool(cap_ok),
            "concurrent_wall_s": round(conc_wall, 2), "sequential_sum_s": round(seq_sum, 2),
            "overlap_ratio": round(conc_wall / seq_sum, 3) if seq_sum else None,
            "genuine_overlap": bool(overlap), "outputs_pairwise_distinct": distinct}
        print(f"concurrent8: exact={exact} distinct={distinct} wall={conc_wall:.1f}s vs seq_sum={seq_sum:.1f}s overlap={overlap}", flush=True)
        assert all(exact), "concurrent session not token-exact (cross-session contamination?)"
        assert cap_ok, f"per-session budget cap violated: {budgets}"
        assert distinct, "concurrent outputs not pairwise distinct (session mix-up?)"
        assert overlap, "no wall-clock overlap at pool=8"

        # pooled reuse after concurrency
        r3, wall3 = completion(PROMPTS[0], "adaptive")
        ok3 = r3.get("tokens") == baselines[0]
        results["checks"]["reuse_after_concurrent"] = {"token_exact": ok3, "wall_s": round(wall3, 2)}
        print(f"reuse: exact={ok3}", flush=True)
        assert ok3, "pooled backend reuse corrupted (reset broken)"

        results["rss_mb_during"] = rss_mb(proc.pid)
        post("/shutdown", {}, timeout=30)
        rc = proc.wait(timeout=90)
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
    p = ROOT / "benchmarks" / "results" / f"scheduler8_test_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nALL STEP-1 CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
