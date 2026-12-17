"""MOSAIC 2.0 Step 3a: sticky multi-turn sessions (pinning + telemetry).

Starts python/mosaic_server.py (--pool 4 --threads 1) and verifies:
 1. unmanaged baselines for 6 growing-history turns (2 sessions x 3 turns)
 2. interleaved sticky adaptive turns: every turn token-exact vs its own
    baseline, prefix_overlap_tokens > 0 and reused_tokens >= 8 on turns 2-3
    (true block-aligned KV reuse, primed = prompt - reused)
 2b. divergent-prompt sticky turn falls back to reused_tokens == 0, exact;
    sticky-unmanaged reuse turn exact; adaptive-after-unmanaged (snapshot
    boundary lags in-context) exact
 3. concurrent sticky turns (A4+B4 in threads): both exact, outputs distinct
 4. /metrics shows both sessions pinned; POST /session/close releases them
 5. anonymous reuse after close: token-exact (pool restored); shutdown exit 0
Records reuse potential = mean(prefix_overlap / n_prompt_tokens) over turns>=2.
Writes benchmarks/results/sticky_test_<ts>.json. Manual run:
  python3 benchmarks/test_sticky_sessions.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
PORT = 18104
BASE = f"http://127.0.0.1:{PORT}"

A_BASE = "The history of the railway began in the early nineteenth century, when steam locomotives carried passengers between industrial towns. "
A_CONT = ["Engineers extended the line across the valley, building stone bridges over the river. ",
          "Passengers described the journey in letters home, marveling at the speed of the new trains. ",
          "By winter the railway reached the northern port, connecting mines, mills, and markets. "]
B_BASE = "It is a truth universally acknowledged, that a single man in possession of a good fortune must be in want of a wife. "
B_CONT = ["However little known the feelings of such a man may be, his neighbours soon formed strong opinions. ",
          "The ball at the hall lasted until midnight, with music, dancing, and whispered rumours. ",
          "By morning every family in the village knew the details of the engagement. "]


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
    log = open("/tmp/mosaic_sticky_test.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(PORT), "--pool", "4", "--threads", "1"],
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
            raise RuntimeError("server did not come up; see /tmp/mosaic_sticky_test.log")
        print("health:", h, flush=True)

        def completion(prompt, arm, session_id=None, sticky=False):
            body = {"prompt": prompt, "arm": arm, "max_tokens": 16}
            if session_id is not None:
                body["session_id"] = session_id
            if sticky:
                body["sticky"] = True
            t0 = time.perf_counter()
            r = post("/completion", body)
            assert "error" not in r, r
            return r, time.perf_counter() - t0

        sessions = {"sA": (A_BASE, A_CONT), "sB": (B_BASE, B_CONT)}
        baselines = {}
        for sid, (base, conts) in sessions.items():
            for turn in range(3):
                p = hist(base, conts, turn)
                r, _ = completion(p, "unmanaged")
                baselines[(sid, turn)] = r["tokens"]

        overlaps, turn_checks = [], {}
        for turn in range(3):
            for sid, (base, conts) in sessions.items():
                p = hist(base, conts, turn)
                r, wall = completion(p, "adaptive", session_id=sid, sticky=True)
                ok = r["tokens"] == baselines[(sid, turn)]
                ov = r.get("prefix_overlap_tokens", 0)
                turn_checks[f"{sid}_t{turn}"] = {"token_exact": ok, "wall_s": round(wall, 2),
                                                 "prefix_overlap_tokens": ov,
                                                 "reused_tokens": r.get("reused_tokens"),
                                                 "primed_tokens": r.get("primed_tokens"),
                                                 "n_prompt_tokens": r.get("n_prompt_tokens"),
                                                 "demoted": r.get("demoted")}
                if turn >= 1:
                    overlaps.append(ov / max(1, r.get("n_prompt_tokens", 1)))
                    assert ov > 0, f"{sid} turn {turn}: prefix overlap 0 (telemetry broken)"
                    assert (r.get("reused_tokens") or 0) >= 8, f"{sid} turn {turn}: no KV reuse {r}"
                    assert r.get("reused_tokens", 0) + r.get("primed_tokens", 0) == r.get("n_prompt_tokens"), r
                else:
                    assert r.get("reused_tokens") == 0, f"{sid} turn 0 reused unexpectedly {r}"
                assert ok, f"{sid} turn {turn} not token-exact"
        results["checks"]["interleaved_turns"] = turn_checks
        results["reuse_potential_mean"] = round(sum(overlaps) / len(overlaps), 4) if overlaps else None
        print(f"interleaved sticky turns: 6/6 exact, reuse_potential={results['reuse_potential_mean']}", flush=True)

        # concurrent sticky turn 4 for both sessions
        pA, pB = hist(A_BASE, A_CONT, 3) if False else (hist(A_BASE, A_CONT + ["The timetable was printed in every station waiting room. "], 3),
                                                        hist(B_BASE, B_CONT + ["Letters arrived daily, each one carefully sealed and addressed. "], 3))
        baseA, _ = completion(pA, "unmanaged")
        baseB, _ = completion(pB, "unmanaged")
        out = {}
        def worker(name, prompt, sid):
            try:
                out[name] = completion(prompt, "adaptive", session_id=sid, sticky=True)
            except Exception as e:
                out[name] = ({"error": str(e)}, -1)

        ths = [threading.Thread(target=worker, args=("A", pA, "sA")),
               threading.Thread(target=worker, args=("B", pB, "sB"))]
        for t in ths: t.start()
        for t in ths: t.join()
        ra, rb = out["A"][0], out["B"][0]
        exA, exB = ra.get("tokens") == baseA["tokens"], rb.get("tokens") == baseB["tokens"]
        results["checks"]["concurrent_sticky_t4"] = {"A_exact": exA, "B_exact": exB,
                                                     "distinct": ra.get("tokens") != rb.get("tokens")}
        print(f"concurrent sticky: A_exact={exA} B_exact={exB}", flush=True)
        assert exA and exB, "concurrent sticky turn not token-exact"
        assert ra.get("tokens") != rb.get("tokens"), "sticky session outputs identical (mix-up?)"
        results["checks"]["concurrent_sticky_t4"].update(
            {"A_reused": ra.get("reused_tokens"), "B_reused": rb.get("reused_tokens")})

        # 2b-i: divergent prompt -> reuse falls back to 0, still token-exact
        pD = "Completely different opening about ocean tides and lunar cycles over coastal towns. "
        baseD, _ = completion(pD, "unmanaged")
        rD, _ = completion(pD, "adaptive", session_id="sA", sticky=True)
        results["checks"]["divergent_fallback"] = {"token_exact": rD.get("tokens") == baseD["tokens"],
                                                   "reused_tokens": rD.get("reused_tokens"),
                                                   "prefix_overlap_tokens": rD.get("prefix_overlap_tokens")}
        assert rD.get("tokens") == baseD["tokens"], "divergent sticky turn not token-exact"
        assert rD.get("reused_tokens") == 0, f"divergent turn reused prefix unexpectedly {rD}"
        print(f"divergent fallback: exact=True reused=0 overlap={rD.get('prefix_overlap_tokens')}", flush=True)

        # 2b-ii: sticky unmanaged reuse (KV in context), then adaptive after it
        # (handle snapshot boundary lags the in-context boundary -> capped reuse)
        rU, _ = completion(pB, "unmanaged", session_id="sB", sticky=True)
        results["checks"]["unmanaged_sticky_reuse"] = {"token_exact": rU.get("tokens") == baseB["tokens"],
                                                       "reused_tokens": rU.get("reused_tokens")}
        assert rU.get("tokens") == baseB["tokens"], "unmanaged sticky reuse not token-exact"
        assert (rU.get("reused_tokens") or 0) >= 8, f"unmanaged sticky turn did not reuse {rU}"
        rU2, _ = completion(pB, "adaptive", session_id="sB", sticky=True)
        results["checks"]["adaptive_after_unmanaged"] = {"token_exact": rU2.get("tokens") == baseB["tokens"],
                                                         "reused_tokens": rU2.get("reused_tokens")}
        assert rU2.get("tokens") == baseB["tokens"], "adaptive-after-unmanaged not token-exact"
        print(f"unmanaged reuse={rU.get('reused_tokens')} adaptive-after-unmanaged reused={rU2.get('reused_tokens')} exact=True", flush=True)

        m = get("/metrics")
        pinned = m.get("pinned_sessions")
        results["checks"]["pinned_before_close"] = pinned
        print("pinned before close:", pinned, flush=True)
        assert pinned == ["sA", "sB"], f"pinned_sessions={pinned}"

        for sid in ("sA", "sB"):
            rc = post("/session/close", {"session_id": sid})
            assert rc.get("released") is True, rc
        m = get("/metrics")
        results["checks"]["pinned_after_close"] = m.get("pinned_sessions")
        assert m.get("pinned_sessions") == [], m.get("pinned_sessions")
        print("closed: pinned=[]", flush=True)

        r3, _ = completion(hist(A_BASE, A_CONT, 2), "adaptive")  # anonymous reuse
        ok3 = r3.get("tokens") == baselines[("sA", 2)]
        results["checks"]["anon_reuse_after_close"] = {"token_exact": ok3}
        assert ok3, "anonymous reuse after close not token-exact"
        print(f"anon reuse after close: exact={ok3}", flush=True)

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
    p = ROOT / "benchmarks" / "results" / f"sticky_test_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nALL STICKY CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
