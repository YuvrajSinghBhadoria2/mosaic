"""Option A verification: MOSAIC hook inside upstream llama-server binary.

Launches the patched llama-server (~/open-discovery/llama.cpp/build-server/bin/llama-server)
twice: vanilla (no env) and MOSAIC-hooked (MOSAIC_SERVER_DEMOTE=1). Asserts:
 1. hooked completion token-identical to vanilla (byte-exact restore in-server)
 2. hook log line present with demoted>0 (offload path exercised in binary)
 3. two concurrent hooked requests (parallel=2 slots) both token-exact
Writes benchmarks/results/llama_server_upstream_test_<ts>.json. Skip (exit 0)
if binary/model missing. Run: python3 benchmarks/test_llama_server_upstream.py
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, threading, time, urllib.request

BIN = pathlib.Path.home() / "open-discovery/llama.cpp/build-server/bin/llama-server"
MODEL = os.environ.get("MOSAIC_MODEL", str(pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"))
PROMPT_A = ("The history of the railway began in the early nineteenth century, when steam "
            "locomotives first carried passengers between industrial towns in northern England. ") * 30
PROMPT_B = ("It is a truth universally acknowledged, that a single man in possession of a good "
            "fortune, must be in want of a wife. However little known the feelings or views of "
            "such a man may be on his first entering a neighbourhood, this truth is so well fixed ") * 3


def post(port, obj, timeout=300):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/completion", data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def wait_health(port, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if json.loads(r.read()).get("status") == "ok":
                    return True
        except Exception:
            time.sleep(2)
    return False


def launch(port, hooked):
    env = dict(os.environ)
    if hooked:
        env["MOSAIC_SERVER_DEMOTE"] = "1"
        env["MOSAIC_BUDGET_FRAC"] = "0.35"
    log = open(f"/tmp/llama_upstream_{port}.log", "w")
    proc = subprocess.Popen([str(BIN), "-m", MODEL, "--host", "127.0.0.1", "--port", str(port),
                             "-c", "2048", "--parallel", "2", "-ctk", "f32", "-ctv", "f32",
                             "-t", "4", "--n-gpu-layers", "0"],
                            env=env, stdout=log, stderr=subprocess.STDOUT)
    if not wait_health(port):
        proc.terminate()
        raise RuntimeError(f"upstream server on {port} did not come up; see /tmp/llama_upstream_{port}.log")
    return proc, log


def completion(port, prompt):
    r = post(port, {"prompt": prompt, "n_predict": 24, "temperature": 0})
    return r["content"], r


def main():
    if not (BIN.exists() and pathlib.Path(MODEL).exists()):
        print(f"SKIP: binary exists={BIN.exists()} model exists={pathlib.Path(MODEL).exists()}")
        return 0
    results = {"checks": {}}
    van, vlog = launch(18095, hooked=False)
    hk, hlog = launch(18096, hooked=True)
    try:
        text_a_vanilla, _ = completion(18095, PROMPT_A)
        text_b_vanilla, _ = completion(18095, PROMPT_B)
        text_a_hooked, _ = completion(18096, PROMPT_A)
        ok1 = text_a_hooked == text_a_vanilla
        results["checks"]["hooked_exact_promptA"] = ok1
        print(f"hooked==vanilla sequential (A): {ok1}", flush=True)
        assert ok1, "hooked server output differs from vanilla (restore not byte-exact)"

        def concurrent(port):
            out = {}

            def worker(name, prompt):
                try:
                    out[name] = completion(port, prompt)[0]
                except Exception as e:
                    out[name] = f"ERR {e}"

            t0 = time.perf_counter()
            ths = [threading.Thread(target=worker, args=("A", PROMPT_A)),
                   threading.Thread(target=worker, args=("B", PROMPT_B))]
            for t in ths: t.start()
            for t in ths: t.join()
            return out, time.perf_counter() - t0

        # NOTE: vanilla concurrent != vanilla sequential (batched-decode numerics
        # flip greedy tokens) - verified separately. Correct criterion:
        # hooked-concurrent == vanilla-concurrent under identical batching.
        vc, vc_wall = concurrent(18095)
        out, conc_wall = concurrent(18096)
        seq_diverges = (vc.get("A") != text_a_vanilla) or (vc.get("B") != text_b_vanilla)
        ok_a = out.get("A") == vc.get("A")
        ok_b = out.get("B") == vc.get("B")
        results["checks"]["concurrent"] = {"A_exact_vs_vanilla_concurrent": ok_a,
                                           "B_exact_vs_vanilla_concurrent": ok_b,
                                           "vanilla_concurrent_diverges_from_sequential": bool(seq_diverges),
                                           "wall_s": round(conc_wall, 2), "vanilla_wall_s": round(vc_wall, 2)}
        print(f"concurrent: hooked==vanilla-concurrent A={ok_a} B={ok_b} wall={conc_wall:.1f}s (vanilla conc div={seq_diverges})", flush=True)
        assert ok_a and ok_b, "concurrent hooked requests differ from vanilla concurrent (hook contamination)"
    finally:
        for proc, log in ((van, vlog), (hk, hlog)):
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=15)
                except Exception: proc.kill()
            log.close()
    hook_log = pathlib.Path("/tmp/llama_upstream_18096.log").read_text(errors="replace")
    hook_lines = [ln for ln in hook_log.splitlines() if "MOSAIC hook" in ln]
    results["hook_log_lines"] = hook_lines[:6]
    demoted_pos = any("demoted 0," not in ln and "demoted" in ln for ln in hook_lines)
    results["checks"]["hook_exercised"] = demoted_pos
    print("hook log lines:", hook_lines[:3], flush=True)
    assert hook_lines, "no MOSAIC hook log lines in hooked server (hook did not run)"
    assert demoted_pos, "hook ran but demoted==0 on all requests (offload not exercised)"
    ts = time.strftime("%Y%m%d_%H%M%S")
    p = pathlib.Path("benchmarks/results") / f"llama_server_upstream_test_{ts}.json"
    p.write_text(json.dumps(results, indent=2))
    print(f"\nUPSTREAM OPTION-A CHECKS PASSED -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
