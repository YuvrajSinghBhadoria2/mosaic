"""MOSAIC 2.0 predictive-vs-reactive driver (EXPERIMENT_PLAN §4/§7/§8.1).

Modes:
  --gen-references   unmanaged reference tokens for all 112 trace requests
                     (single backend, threads=1, reset between requests)
  --pilot --arm reactive|predictive
                     Phase-0 pilot episode: 8 pinned sticky sessions,
                     pool=8/threads=1, closed-loop arrivals with think
                     times (I=0s, B=2s), pressure barriers between turn
                     pairs via /pressure + squeezer (alloc>=90% target,
                     40s timeout, +1s settle logged). Driver passes
                     budget_frac explicitly per request (phase value).
                     Shared-budget guardrail: aggregate cap 384MB split
                     fixed-share across 8 sessions (48MB/session) via
                     --total-ram-budget-mb; pressure coupling acts through
                     the explicit per-request budget_frac (§4.3).
Pilot artifacts are NOT confirmatory evidence (§8.1.3).
"""
from __future__ import annotations
import argparse, glob, json, os, pathlib, shutil, statistics, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
LIB = pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib"
TRACE = ROOT / "benchmarks" / "manifests" / "mosaic2_trace_v1.json"
STATUS = ROOT / "build" / "exp_ssd" / "pressure_status.json"


def post(base, path, obj, timeout=900):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(base, path, timeout=30):
    with urllib.request.urlopen(base + path, timeout=timeout) as r:
        return json.loads(r.read())


def percentile(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def wait_health(base, proc, logpath):
    for _ in range(180):
        try:
            return get(base, "/health", timeout=5)
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError(f"server exited early rc={proc.poll()}; see {logpath}")
            time.sleep(2)
    raise RuntimeError("server did not come up")


def wipe_ssd_dirs():
    for d in glob.glob(str(ROOT / "build" / "exp_ssd" / "server_*")):
        shutil.rmtree(d, ignore_errors=True)


def gen_references(manifest):
    port = 18110
    base = f"http://127.0.0.1:{port}"
    wipe_ssd_dirs()
    log = open("/tmp/mosaic2_refs.log", "w")
    proc = subprocess.Popen([sys.executable, "python/mosaic_server.py", "--model", MODEL,
                             "--port", str(port), "--pool", "1", "--threads", "1"],
                            cwd=ROOT, env=dict(os.environ, MOSAIC_MODEL=MODEL),
                            stdout=log, stderr=subprocess.STDOUT)
    refs = {}
    try:
        wait_health(base, proc, "/tmp/mosaic2_refs.log")
        for r in manifest["requests"]:
            resp = post(base, "/completion", {"prompt": r["prompt"], "arm": "unmanaged",
                                              "max_tokens": r["max_tokens"]})
            assert "error" not in resp, (r["request_id"], resp)
            assert resp["n_prompt_tokens"] == r["prompt_tokens"], (r["request_id"], resp["n_prompt_tokens"])
            refs[r["request_id"]] = resp["tokens"]
            print(f"ref {r['request_id']} done ({len(refs)}/112)", flush=True)
        post(base, "/shutdown", {}, timeout=30)
        rc = proc.wait(timeout=90)
        assert rc == 0, rc
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=15)
            except Exception: proc.kill()
        log.close()
    ts = time.strftime("%Y%m%d_%H%M%S")
    out = {"trace": manifest["trace"], "trace_sha256": _sha(TRACE.read_bytes()),
           "generated": ts, "references": refs}
    stable = ROOT / "benchmarks" / "results" / "mosaic2_trace_references.json"
    stable.write_text(json.dumps(out))
    arch = ROOT / "benchmarks" / "results" / f"mosaic2_references_{ts}.json"
    arch.write_text(json.dumps(out))
    print(f"references -> {stable} (archived {arch})")
    return stable


def _sha(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


def pilot_episode(manifest, references, arm):
    port = 18111
    base = f"http://127.0.0.1:{port}"
    wipe_ssd_dirs()
    ts = time.strftime("%Y%m%d_%H%M%S")
    log = open(f"/tmp/mosaic2_pilot_{arm}.log", "w")
    cmd = [sys.executable, "python/mosaic_server.py", "--model", MODEL, "--port", str(port),
           "--pool", "8", "--threads", "1", "--max-sessions", "8",
           "--total-ram-budget-mb", "384"]
    if arm == "predictive":
        cmd.append("--predictor-v2")
    proc = subprocess.Popen(cmd, cwd=ROOT, env=dict(os.environ, MOSAIC_MODEL=MODEL),
                            stdout=log, stderr=subprocess.STDOUT)
    sq = subprocess.Popen([sys.executable, "benchmarks/pressure_squeezer.py", "--max-mb", "6144"],
                          cwd=ROOT, stdout=open(f"/tmp/mosaic2_squeezer_{arm}.log", "w"), stderr=subprocess.STDOUT)
    wait_health(base, proc, f"/tmp/mosaic2_pilot_{arm}.log")
    reqs_by_session = {}
    for r in manifest["requests"]:
        reqs_by_session.setdefault(r["session_id"], []).append(r)
    for v in reqs_by_session.values():
        v.sort(key=lambda r: r["turn"])
    phases = manifest["phases"]
    phase_of_turn = {}
    for p in phases:
        for t in p["turns"]:
            phase_of_turn[t] = p
    events = {p["name"]: threading.Event() for p in phases}
    events["W"].set()
    completed = {sid: 0 for sid in reqs_by_session}
    lock = threading.Lock()
    records, barriers = [], []
    errors = []
    jsonl_path = ROOT / "benchmarks" / "results" / f"mosaic2_pilot_{arm}_{ts}.jsonl"
    jsonl_f = open(jsonl_path, "w")

    def post_retry(path, obj, timeout=60, tries=5):
        last = None
        for _ in range(tries):
            try:
                return post(base, path, obj, timeout=timeout)
            except Exception as e:
                last = e
                time.sleep(2)
        raise last

    def coordinator():
        # initial W barrier: pressure 0
        post_retry("/pressure", {"level": 0.0}, timeout=60)
        for prev, nxt in zip(phases, phases[1:]):
            need_turn = prev["turns"][-1]
            t0 = time.perf_counter()
            while True:
                with lock:
                    done = all(completed[s] >= need_turn for s in completed)
                if done:
                    break
                time.sleep(0.5)
            resp = post_retry("/pressure", {"level": nxt["level"]}, timeout=60)
            target = resp.get("squeezer_target_mb", 0)
            ok = False
            deadline = time.perf_counter() + 40
            while time.perf_counter() < deadline:
                try:
                    st = json.loads(STATUS.read_text())
                except Exception:
                    st = {}
                if (target == 0 and st.get("alloc_mb", 1) == 0) or (target > 0 and st.get("alloc_mb", 0) >= 0.9 * target):
                    ok = True
                    break
                time.sleep(0.5)
            time.sleep(1.0)
            barriers.append({"to_phase": nxt["name"], "level": nxt["level"], "target_mb": target,
                             "squeezer_ok": ok, "barrier_s": round(time.perf_counter() - t0, 2)})
            print(f"barrier -> {nxt['name']} level={nxt['level']} target={target}MB ok={ok}", flush=True)
            events[nxt["name"]].set()

    def session_worker(sid, cls):
        think = 2.0 if cls == "batch" else 0.0
        for r in reqs_by_session[sid]:
            ph = phase_of_turn[r["turn"]]
            events[ph["name"]].wait(timeout=1800)
            body = {"prompt": r["prompt"], "arm": "adaptive", "max_tokens": r["max_tokens"],
                    "session_id": sid, "sticky": True, "budget_frac": r["budget_frac"],
                    "slo_class": cls}
            t0 = time.perf_counter()
            try:
                resp = post(base, "/completion", body)
            except Exception as e:
                errors.append({"request_id": r["request_id"], "error": f"{type(e).__name__}: {e}"})
                resp = {"error": str(e)}
            lat = time.perf_counter() - t0
            try:
                rec = {"request_id": r["request_id"], "session_id": sid, "slo_class": cls,
                       "turn": r["turn"], "phase": r["phase"], "trace_index": r["trace_index"],
                       "prompt_tokens": r["prompt_tokens"], "max_tokens": r["max_tokens"],
                       "budget_frac_sent": r["budget_frac"], "latency_s": round(lat, 3),
                       "token_exact": resp.get("tokens") == references.get(r["request_id"]),
                       "tokens": resp.get("tokens"), "demoted": resp.get("demoted"),
                       "tier_counts": resp.get("tier_counts_after_demote"),
                       "ssd_bytes_written": resp.get("ssd_bytes_written"),
                       "ssd_bytes_read": resp.get("ssd_bytes_read"),
                       "reused_tokens": resp.get("reused_tokens"), "primed_tokens": resp.get("primed_tokens"),
                       "budget_bytes": resp.get("budget_bytes"),
                       "predictor_v2": resp.get("predictor_v2"), "error": resp.get("error")}
            except Exception as e:  # never let a worker die silently (coordinator would stall)
                errors.append({"request_id": r["request_id"], "record_error": f"{type(e).__name__}: {e}"})
                rec = {"request_id": r["request_id"], "session_id": sid, "turn": r["turn"],
                       "phase": r["phase"], "latency_s": round(lat, 3), "token_exact": False, "error": str(e)}
            with lock:
                records.append(rec)
                completed[sid] = r["turn"]
                jsonl_f.write(json.dumps(rec) + "\n")
                jsonl_f.flush()
                print(f"[{len(records)}/112] {r['request_id']} lat={lat:.1f}s exact={rec.get('token_exact')}", flush=True)
            if r["turn"] < 14 and think:
                time.sleep(think)

    threads = [threading.Thread(target=coordinator, daemon=True, name="coordinator")]
    threads[0].start()
    t_ep0 = time.perf_counter()
    workers = []
    sess_cls = {}
    for r in manifest["requests"]:
        sess_cls[r["session_id"]] = r["slo_class"]
    for sid, cls in sess_cls.items():
        th = threading.Thread(target=session_worker, args=(sid, cls), name=sid)
        th.start()
        workers.append(th)
    for th in workers:
        th.join(timeout=3600)
    makespan = time.perf_counter() - t_ep0
    metrics = {}
    try:
        metrics = get(base, "/metrics", timeout=60)
    except Exception as e:
        errors.append({"metrics_error": str(e)})
    shutdown_rc = None
    try:
        post(base, "/shutdown", {}, timeout=30)
        shutdown_rc = proc.wait(timeout=90)
    except Exception as e:
        errors.append({"shutdown_error": str(e)})
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=15)
            except Exception: proc.kill()
        log.close()
        sq.terminate()
        try: sq.wait(timeout=15)
        except Exception: sq.kill()

    jsonl_f.close()
    records.sort(key=lambda x: x["trace_index"])
    scored = [r for r in records if r["phase"] != "W"]
    exact_n = sum(1 for r in records if r["token_exact"])
    div = [r for r in records if r.get("predictor_v2") and abs(r["predictor_v2"].get("budget_predictive", 0) - r["predictor_v2"].get("budget_reactive", 0)) > 0.05]
    summary = {
        "arm": arm, "note": "Phase-0 pilot episode (plan s8.1); not confirmatory evidence",
        "n_requests": len(records), "n_exact": exact_n,
        "p95_interactive_scored_s": percentile([r["latency_s"] for r in scored if r["slo_class"] == "interactive"], 0.95),
        "p95_batch_scored_s": percentile([r["latency_s"] for r in scored if r["slo_class"] == "batch"], 0.95),
        "median_interactive_scored_s": percentile([r["latency_s"] for r in scored if r["slo_class"] == "interactive"], 0.5),
        "makespan_s": round(makespan, 1),
        "demoted_total": sum(r["demoted"] or 0 for r in records),
        "ssd_bytes_written_total": sum(r["ssd_bytes_written"] or 0 for r in records),
        "ssd_bytes_read_total": sum(r["ssd_bytes_read"] or 0 for r in records),
        "divergence_n": len(div) if arm == "predictive" else None,
        "divergence_fraction": (len(div) / len(records)) if arm == "predictive" and records else None,
        "errors": errors, "barriers": barriers, "shutdown_exit_code": shutdown_rc,
        "server_rss_peak_mb": metrics.get("server_rss_peak_mb"),
        "predictor_phase_lengths": (metrics.get("predictor_v2") or {}).get("phase_lengths"),
    }
    out = {"trace": manifest["trace"], "trace_sha256": _sha(TRACE.read_bytes()),
           "arm": arm, "summary": summary, "records": records}
    p = ROOT / "benchmarks" / "results" / f"mosaic2_pilot_{arm}_{ts}.json"
    p.write_text(json.dumps(out, indent=1))
    print(f"pilot {arm}: exact={exact_n}/{len(records)} p95I={summary['p95_interactive_scored_s']} "
          f"makespan={summary['makespan_s']}s divergence_frac={summary['divergence_fraction']} -> {p}")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen-references", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--arm", choices=["reactive", "predictive"], default="reactive")
    ap.add_argument("--references", default=str(ROOT / "benchmarks" / "results" / "mosaic2_trace_references.json"))
    a = ap.parse_args()
    if not (pathlib.Path(MODEL).exists() and LIB.exists()):
        print(f"SKIP: model/libllama missing model={MODEL} lib={LIB.exists()}")
        return 0
    manifest = json.loads(TRACE.read_text())
    if a.gen_references:
        gen_references(manifest)
    elif a.pilot:
        refs = json.loads(pathlib.Path(a.references).read_text())["references"]
        pilot_episode(manifest, refs, a.arm)
    else:
        ap.error("--gen-references or --pilot required")
    return 0


if __name__ == "__main__":
    sys.exit(main())
