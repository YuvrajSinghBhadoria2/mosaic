"""MOSAIC 2.0 Step-3 pilot: pressure-step forecaster (glide) vs reactive step.

Per arm (fresh server pool=1): unmanaged baseline -> pressure 35% -> 16 adaptive
completions -> pressure 70% -> 8 adaptive completions. With --predictor, the
budget glides 0.72->0.44 over requests 13..16 at the 35% level (anticipating
the step); without, it steps instantly at 70%. Exploratory pilot ONLY (not the
preregistered confirmatory experiment in research/MOSAIC2_EXPERIMENT_PLAN.md):
2 reps/arm alternating order, success = glide post-step first-4 mean latency
< step first-4 mean latency, with every completion token-exact vs baseline.
Writes benchmarks/results/predictor_pilot_<ts>.json.
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18103
BASE = f"http://127.0.0.1:{PORT}"
PROMPT = ("The history of the railway began in the early nineteenth century, when steam "
          "locomotives first carried passengers between industrial towns in northern England. ") * 12
ARMS = [("step", False), ("glide", True), ("glide", True), ("step", False)]  # ABBA order


def post(path, obj, timeout=600):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path, timeout=30):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())


def run_arm(name, predictor):
    env = dict(os.environ, MOSAIC_MODEL=MODEL)
    log = open(f"/tmp/predictor_pilot_{name}_{int(time.time())}.log", "w")
    args = [sys.executable, "python/mosaic_server.py", "--model", MODEL,
            "--port", str(PORT), "--pool", "1", "--threads", "2"]
    if predictor:
        args.append("--predictor")
    proc = subprocess.Popen(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                get("/health", timeout=5)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up")

        def completion(arm="adaptive"):
            t0 = time.perf_counter()
            r = post("/completion", {"prompt": PROMPT, "arm": arm, "max_tokens": 16})
            assert "error" not in r, r
            return r, time.perf_counter() - t0

        base, _ = completion("unmanaged")
        post("/pressure", {"level": 0.35})
        warm = []
        for _ in range(16):
            r, w = completion()
            assert r["tokens"] == base["tokens"], "warmup not token-exact"
            warm.append(round(w, 3))
        post("/pressure", {"level": 0.70})
        post_lats, post_dem = [], []
        for _ in range(8):
            r, w = completion()
            assert r["tokens"] == base["tokens"], "post-step not token-exact"
            post_lats.append(round(w, 3))
            post_dem.append(r.get("demoted"))
        post("/shutdown", {}, timeout=30)
        rc = proc.wait(timeout=90)
        assert rc == 0, f"shutdown rc={rc}"
        first4 = sum(post_lats[:4]) / 4
        return {"arm": name, "predictor": predictor, "warm_latencies": warm,
                "post_step_latencies": post_lats, "post_step_demoted": post_dem,
                "post_step_first4_mean_s": round(first4, 3),
                "total_s": round(sum(warm) + sum(post_lats), 2), "shutdown_exit_code": rc}
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=15)
            except Exception: proc.kill()
        log.close()


def main():
    if not (pathlib.Path(MODEL).exists() and LIB.exists()):
        print(f"SKIP: model/lib missing model={pathlib.Path(MODEL).exists()} lib={LIB.exists()}")
        return 0
    runs = []
    for name, pred in ARMS:
        res = run_arm(name, pred)
        runs.append(res)
        print(f"{name}: post-step first4 mean={res['post_step_first4_mean_s']}s total={res['total_s']}s", flush=True)
    by_arm = {}
    for arm in ("step", "glide"):
        vals = [r["post_step_first4_mean_s"] for r in runs if r["arm"] == arm]
        by_arm[arm] = {"first4_means": vals, "mean": round(sum(vals) / len(vals), 3)}
    out = {"arms": runs, "summary": by_arm,
           "pilot_directional_glide_better": by_arm["glide"]["mean"] < by_arm["step"]["mean"]}
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = ROOT / "benchmarks" / "results" / f"predictor_pilot_{ts}.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"\nPILOT DONE -> {p}")
    print("summary:", by_arm, "glide_better:", out["pilot_directional_glide_better"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
