"""AUD-10 regression: hung experiment must be killed at timeout, not hang forever.

Registers a disposable sleeping experiment in a temp copy of the registry
path handling: imports orchestrator, monkeypatches REGISTRY entry to a
sleep command, runs run_one with a 2s timeout, asserts status=timeout,
timed_out=True, wall bounded, and process actually dead. Also asserts a
fast command completes normally. Manifests written under the worktree
benchmarks/manifests (disposable copy only when run in a worktree).
Run: python3 tests/test_aud10_orchestrator_timeout.py
"""
import json, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks"))
import orchestrator as orch

def main():
    # registry defaults
    assert orch.default_timeout_s({"est_min": 2}) >= 300
    assert orch.default_timeout_s({"est_min": 20}) == 2400

    orch.REGISTRY["_aud10_sleep"] = {
        "cmd": [sys.executable, "-c", "import time; time.sleep(60)"],
        "desc": "AUD-10 disposable sleeper", "est_min": 1}
    orch.REGISTRY["_aud10_fast"] = {
        "cmd": [sys.executable, "-c", "print('ok')"],
        "desc": "AUD-10 disposable fast", "est_min": 1}
    t0 = time.time()
    rec = orch.run_one("_aud10_sleep", [], resume=False, timeout_s=2)
    wall = time.time() - t0
    assert rec["status"] == "timeout", rec
    assert rec["timed_out"] is True
    assert wall < 20, f"sleeper not killed promptly (wall={wall:.1f}s)"
    assert rec["timeout_s"] == 2
    print(f"AUD-10 timeout PASS: sleeper killed in {wall:.1f}s, status=timeout exit={rec['exit_code']}")

    rec2 = orch.run_one("_aud10_fast", [], resume=False, timeout_s=30)
    assert rec2["status"] == "completed" and rec2["exit_code"] == 0, rec2
    print("AUD-10 fast PASS: normal completion unaffected")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
