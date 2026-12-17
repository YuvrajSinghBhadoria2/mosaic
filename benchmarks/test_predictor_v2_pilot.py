"""MOSAIC 2.0 Step 3c Phase-0 pilot: predictor v2 manipulation check.

Pilot only (MOSAIC2_EXPERIMENT_PLAN.md §8.1): NOT confirmatory evidence.
Starts python/mosaic_server.py --predictor-v2 (pool 4, threads 1) and runs
a scripted sequence: unmanaged baselines, two pressure steps, sticky
interactive turns (growing prompts, high reuse) and batch turns.
Verifies:
 1. every adaptive turn token-exact vs its unmanaged baseline
 2. predictor_v2 decision log present per adaptive response (causal fields:
    p_reuse, both budgets, inputs_hash)
 3. manipulation check: >=10% of adaptive decisions diverge from the
    reactive budget by >0.05 (preregistered operability threshold)
 4. pressure-step forecast triggered at least once; reuse forecast p>0
    logged for the interactive session after its first reuse turn
 5. shutdown exit 0
Writes benchmarks/results/predictor_v2_pilot_<ts>.json.
Manual run: python3 benchmarks/test_predictor_v2_pilot.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18106
BASE = f"http://127.0.0.1:{PORT}"

A0 = "The history of the railway began in the early nineteenth century, when steam locomotives carried passengers between industrial towns. "
AC = ["Engineers extended the line across the valley, building stone bridges over the river. ",
      "Passengers described the journey in letters home, marveling at the speed of the new trains. ",
      "By winter the railway reached the northern port, connecting mines, mills, and markets. "]
B0 = "It is a truth universally acknowledged, that a single man in possession of a good fortune must be in want of a wife. "
BC = ["However little known the feelings of such a man may be, his neighbours soon formed strong opinions. "]


def hist(base, conts, turn):
    return base + "".join(conts[:turn])


def post(path, obj, timeout=600):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path, timeout=30):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    if not (pathlib.Path(MODEL).exists() and LIB.exists()):
        print(f"SKIP: model={MODEL} exists={pathlib.Path(MODEL).exists()} libllama exists={LIB.exists()}")
        return 0
    env = dict(os.environ, MOSAIC_MODEL=MODEL)
    log = open("/tmp/mosaic_predv2_pilot.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(PORT), "--pool", "4", "--threads", "1", "--predictor-v2"],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"model": MODEL, "note": "Phase-0 pilot (plan s8.1); not confirmatory evidence", "checks": {}}
    try:
        for _ in range(120):
            try:
                h = get("/health", timeout=5)
                break
            except Exception:
                time.sleep(2)
        else:
            raise RuntimeError("server did not come up; see /tmp/mosaic_predv2_pilot.log")
        print("health:", h, flush=True)

        def completion(prompt, arm, session_id=None, slo_class=None, sticky=False):
            body = {"prompt": prompt, "arm": arm, "max_tokens": 16}
            if session_id is not None:
                body["session_id"] = session_id
            if slo_class is not None:
                body["slo_class"] = slo_class
            if sticky:
                body["sticky"] = True
            r = post("/completion", body)
            assert "error" not in r, r
            return r

        post("/pressure", {"level": 0.0})
        prompts = {"A0": hist(A0, AC, 0), "A1": hist(A0, AC, 1), "A2": hist(A0, AC, 2),
                   "A3": hist(A0, AC, 3), "B0": hist(B0, BC, 0), "B1": hist(B0, BC, 1)}
        baselines = {k: completion(p, "unmanaged")["tokens"] for k, p in prompts.items()}
        print("baselines done", flush=True)

        post("/pressure", {"level": 0.35})  # phase length 6 recorded, budget 0.72
        plan = [("sI", "interactive", "A0"), ("sB", "batch", "B0"),
                ("sI", "interactive", "A1"), ("sB", "batch", "B1"),
                ("sI", "interactive", "A2"), ("sI", "interactive", "A3")]
        decisions = []
        for sid, cls, pk in plan:
            r = completion(prompts[pk], "adaptive", session_id=sid, slo_class=cls, sticky=True)
            ok = r["tokens"] == baselines[pk]
            pv = r.get("predictor_v2") or {}
            decisions.append({"session": sid, "cls": cls, "prompt": pk, "token_exact": ok,
                              "reused_tokens": r.get("reused_tokens"), "predictor_v2": pv})
            assert ok, f"{sid} {pk} not token-exact pv={pv}"
            assert pv.get("inputs_hash"), f"missing causal log {r}"
        results["checks"]["decisions"] = decisions
        diverged = [d for d in decisions
                    if abs(d["predictor_v2"].get("budget_predictive", 0) - d["predictor_v2"].get("budget_reactive", 0)) > 0.05]
        frac = len(diverged) / len(decisions)
        triggered = [d for d in decisions if d["predictor_v2"].get("forecast_triggered")]
        reuse_seen = [d for d in decisions if d["session"] == "sI" and (d["predictor_v2"].get("p_reuse") or 0) > 0]
        results["checks"]["manipulation"] = {"n_decisions": len(decisions), "n_diverged": len(diverged),
                                             "divergence_fraction": round(frac, 3),
                                             "n_forecast_triggered": len(triggered),
                                             "reuse_forecast_seen": len(reuse_seen) > 0}
        print(f"decisions={len(decisions)} diverged={len(diverged)} frac={frac:.2f} "
              f"forecast_triggered={len(triggered)} reuse_seen={len(reuse_seen) > 0}", flush=True)
        assert frac >= 0.10, f"manipulation check failed: divergence {frac:.2f} < 0.10"
        assert triggered, "pressure forecast never triggered"
        assert reuse_seen, "reuse forecast p_reuse never > 0 for sI"

        m = get("/metrics")
        pv2 = m.get("predictor_v2") or {}
        results["checks"]["metrics_predictor_v2"] = {"on": pv2.get("on"),
                                                     "phase_lengths": pv2.get("phase_lengths"),
                                                     "log_tail_len": len(pv2.get("log_tail") or [])}
        assert pv2.get("on") is True and len(pv2.get("log_tail") or []) >= len(decisions), pv2
        print("metrics predictor_v2:", results["checks"]["metrics_predictor_v2"], flush=True)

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
    p = ROOT / "benchmarks" / "results" / f"predictor_v2_pilot_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nALL PREDICTOR-V2 PILOT CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
