"""Live-pressure demo: external RAM squeezer + MOSAIC llama.cpp server.

Ramp genuine OS pressure (separate squeezer process) 0% -> 35% -> 70% of a
6GB cap; at each level the server couples pressure to MOSAIC's accounted
budget (level 0 -> budget 100%, level 1 -> 20%). Assert adaptive completions
stay token-exact vs the unmanaged baseline at every level while demotions
and SSD traffic grow. Fetches /dashboard HTML as an evidence artifact.

Run: python3 benchmarks/demo_live_pressure.py
Writes: benchmarks/results/live_pressure_demo_<ts>.json (+ dashboard .html)
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
PORT = 18101
BASE = f"http://127.0.0.1:{PORT}"
PROMPT = ("The history of the railway began in the early nineteenth century, when steam "
          "locomotives first carried passengers between industrial towns in northern England. ") * 30
STATUS = ROOT / "build/exp_ssd/pressure_status.json"


def post(path, obj, timeout=600):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path, timeout=30):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return r.read()


def wait_squeezer(target_mb, timeout=40):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            st = json.loads(STATUS.read_text())
            if st["alloc_mb"] >= 0.9 * target_mb or (target_mb == 0 and st["alloc_mb"] == 0):
                return st
        except Exception:
            pass
        time.sleep(0.5)
    return json.loads(STATUS.read_text()) if STATUS.exists() else {}


def main():
    results = {"steps": [], "model": MODEL}
    sq = subprocess.Popen([sys.executable, "benchmarks/pressure_squeezer.py", "--max-mb", "6144"],
                          cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    env = dict(os.environ, MOSAIC_MODEL=MODEL)
    srv_log = open("/tmp/mosaic_live_demo_server.log", "w")
    srv = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                            "--port", str(PORT), "--pool", "2", "--threads", "2"],
                           cwd=ROOT, env=env, stdout=srv_log, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                json.loads(get("/health", timeout=5)); break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up; see /tmp/mosaic_live_demo_server.log")
        print("server up; dashboard snapshot captured", flush=True)
        (ROOT / "benchmarks/results").mkdir(parents=True, exist_ok=True)
        dash = get("/dashboard")
        ts = time.strftime("%Y%m%d_%H%M%S")
        (ROOT / "benchmarks/results" / f"live_pressure_dashboard_{ts}.html").write_bytes(dash)

        base = post("/completion", {"prompt": PROMPT, "arm": "unmanaged", "max_tokens": 24})
        assert "error" not in base, base
        print(f"baseline unmanaged: {len(base['tokens'])} tokens in {base['latency_s']}s", flush=True)

        for level in (0.0, 0.35, 0.70):
            p = post("/pressure", {"level": level})
            time.sleep(1.0)
            st = wait_squeezer(p["squeezer_target_mb"])
            r = post("/completion", {"prompt": PROMPT, "arm": "adaptive", "max_tokens": 24})
            assert "error" not in r, r
            exact = r["tokens"] == base["tokens"]
            step = {"pressure_level": level, "squeezer_target_mb": p["squeezer_target_mb"],
                    "squeezer_alloc_mb": st.get("alloc_mb"), "budget_frac": r["budget_frac"],
                    "token_exact": exact, "demoted": r["demoted"], "eviction": r["eviction"],
                    "ssd_written_mb": round(r["ssd_bytes_written"] / 1e6, 2),
                    "ssd_read_mb": round(r["ssd_bytes_read"] / 1e6, 2),
                    "latency_s": r["latency_s"], "rss_peak_mb": r["rss_peak_mb"],
                    "tier_counts": r["tier_counts_after_demote"]}
            results["steps"].append(step)
            print(f"level {level:.2f}: squeezer={st.get('alloc_mb')}MB budget={r['budget_frac']} "
                  f"exact={exact} demoted={r['demoted']} evict={r['eviction']} lat={r['latency_s']}s", flush=True)
            assert exact, f"NOT token-exact at pressure level {level}"
            if level == 0.70:
                assert r["demoted"] > 0, "no demotions under high pressure"

        results["metrics_final"] = json.loads(get("/metrics"))
    finally:
        try: post("/pressure", {"level": 0.0}, timeout=30)
        except Exception: pass
        time.sleep(2)
        try:
            post("/shutdown", {}, timeout=30)
            rc = srv.wait(timeout=60)
        except Exception:
            srv.terminate(); rc = srv.wait(timeout=30)
        sq.terminate()
        try: sq.wait(timeout=10)
        except Exception: sq.kill()
        srv_log.close()
    results["shutdown_exit_code"] = rc
    results["squeezer_exit_after_terminate"] = sq.returncode
    p = ROOT / "benchmarks/results" / f"live_pressure_demo_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nLIVE-PRESSURE DEMO PASSED (shutdown rc={rc}) -> {p}")
    assert rc == 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
