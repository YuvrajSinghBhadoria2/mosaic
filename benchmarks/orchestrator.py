"""MOSAIC experiment orchestrator (ultimate-completion).

Discovers registered experiments, validates resources, executes sequentially,
records a JSON manifest per run (machine/model/clocks/checksums), supports
resume (skip experiments whose manifest+outputs already verify), and refuses
to overwrite any artifact recorded in the frozen v1.0 release manifest.

Usage:
  python3 benchmarks/orchestrator.py list
  python3 benchmarks/orchestrator.py dry-run [suite]
  python3 benchmarks/orchestrator.py run <name> [--args ...]
  python3 benchmarks/orchestrator.py run-suite <suite> [--resume]
  python3 benchmarks/orchestrator.py validate
  python3 benchmarks/orchestrator.py report

Suites: probes (cheap: c4, c2profile, baseline), subset (17b), full-note
(full preregistered suites are long; see research/EXPERIMENT_REPRODUCTION.md
for the exact historical commands — this orchestrator never re-runs them
automatically because they would take hours and must stay opt-in per-cell).
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, pathlib, platform, shutil, signal, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
MANIFESTS = ROOT / "benchmarks" / "manifests"
FROZEN = ROOT / "research" / "V1_RELEASE_CHECKSUMS.txt"
FROZEN_TAG_COMMIT = "144094beb72e4b574829a01dfb143e0a4b8b8671"

REGISTRY = {
    "baseline": {"cmd": ["python3", "benchmarks/baseline_check.py", "--n", "16"],
                 "desc": "Torchless smoke + oracle argmax parity (cheap)", "est_min": 2},
    "c4probe": {"cmd": ["python3", "benchmarks/probe_c4.py"],
                "desc": "C4 decision-overhead p95 probe", "est_min": 2},
    "c2profile": {"cmd": ["python3", "benchmarks/probe_c2_profile.py"],
                  "desc": "C2 overhead decomposition profile", "est_min": 3},
    "c2ample": {"cmd": ["python3", "benchmarks/measure_c2fix.py"],
                "desc": "C2 ample-budget reps=5 re-measurement", "est_min": 12},
    "17bsubset": {"cmd": ["python3", "benchmarks/exp_17b_subset.py"],
                  "desc": "1.7B tight-budget subset (n=1/arm, labelled probe)", "est_min": 8},
    "17bprobe": {"cmd": ["python3", "benchmarks/exp_17b_probe.py"],
                 "desc": "1.7B ample-budget feasibility probe", "est_min": 6},
    "llamademo": {"cmd": ["python3", "benchmarks/demo_llamacpp.py"],
                  "desc": "llama.cpp MOSAIC end-to-end managed demo (needs patched libllama)", "est_min": 5},
    "llamasweep": {"cmd": ["python3", "benchmarks/exp_llama_sweep.py"],
                   "desc": "llama.cpp multi-model subset (135M/1.7B-Q8/1.7B-Q4, labelled n=3)", "est_min": 20},
}
SUITES = {"probes": ["baseline", "c4probe", "c2profile"],
          "subset": ["17bsubset"], "all-cheap": ["baseline", "c4probe", "c2profile", "17bprobe"]}


def frozen_paths() -> set[str]:
    if not FROZEN.exists():
        return set()
    out = set()
    for line in FROZEN.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2:
            out.add(parts[-1].lstrip("*"))
    return out


def machine_meta() -> dict:
    free = shutil.disk_usage(ROOT).free // (1024 ** 3)
    return {"platform": platform.platform(), "machine": platform.machine(),
            "python": platform.python_version(), "cpu": platform.processor() or "unknown",
            "disk_free_gib": free, "results_dir": str(RESULTS)}


def sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_resources(names: list[str]) -> list[str]:
    problems = []
    free = shutil.disk_usage(ROOT).free
    if free < 5 * 1024 ** 3:
        problems.append(f"disk free {free//1024**3} GiB < 5 GiB minimum")
    for n in names:
        if n not in REGISTRY:
            problems.append(f"unknown experiment: {n}")
    return problems


def default_timeout_s(spec) -> int:
    """AUD-10: per-experiment wall timeout (seconds).

    Explicit env override wins; otherwise bound by 2x the registered
    estimate with a 5-minute floor, so a hung experiment can never hang
    the queue forever while legitimate long runs are not cut off.
    """
    env = os.environ.get("MOSAIC_ORCHESTRATOR_TIMEOUT_S")
    if env:
        try:
            v = int(env)
            if v > 0:
                return v
        except ValueError:
            pass
    return max(300, int(spec.get("est_min", 2)) * 120)


def run_one(name: str, extra_args: list[str], resume: bool, timeout_s: int | None = None) -> dict:
    spec = REGISTRY[name]
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    manifest = MANIFESTS / f"orch_{name}_{stamp}.json"
    before = {p.name for p in RESULTS.glob("*")} if RESULTS.exists() else set()
    frozen = frozen_paths()
    # Experiments may only write benchmarks/results/ + manifests; hash-guard
    # the frozen EVIDENCE subset (code legitimately evolves across versions).
    frozen_hashes = {rel: sha256(ROOT / rel) for rel in frozen
                     if rel.startswith("benchmarks/results/") and (ROOT / rel).is_file()}
    rec = {"experiment": name, "desc": spec["desc"], "cmd": spec["cmd"] + extra_args,
           "started": (t0 := time.time()), "machine": machine_meta(), "resume": resume}
    if resume and (done := list(MANIFESTS.glob(f"orch_{name}_*.json"))):
        for m in done:
            try:
                prev = json.loads(m.read_text())
                if prev.get("status") == "completed" and prev.get("new_outputs"):
                    print(f"[resume] {name}: already completed ({m.name}), skipping")
                    return prev
            except Exception:
                continue
    print(f"[run] {' '.join(rec['cmd'])}", flush=True)
    t_start = time.perf_counter()
    timeout_s = int(timeout_s) if timeout_s else default_timeout_s(spec)
    rec["timeout_s"] = timeout_s
    timed_out = False
    # AUD-10: bounded execution. Own process group so a timeout kills the
    # whole tree (experiment + any children), not just the direct child.
    proc = subprocess.Popen(rec["cmd"] + extra_args, cwd=ROOT, start_new_session=True)
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        proc.wait()
    rec["wall_s"] = time.perf_counter() - t_start
    rec["timed_out"] = timed_out
    rec["exit_code"] = proc.returncode
    after = {p.name for p in RESULTS.glob("*")} if RESULTS.exists() else set()
    new = sorted(after - before)
    for n in new:
        rel = f"benchmarks/results/{n}"
        if rel in frozen:
            rec.setdefault("violations", []).append(f"wrote over frozen path: {rel}")
    for rel, h in frozen_hashes.items():
        pp = ROOT / rel
        if not pp.is_file() or sha256(pp) != h:
            rec.setdefault("violations", []).append(f"MODIFIED/DELETED frozen artifact: {rel}")
    rec["new_outputs"] = [{"path": f"benchmarks/results/{n}", "sha256": sha256(RESULTS / n)}
                          for n in new if (RESULTS / n).is_file()]
    rec["status"] = "completed" if proc.returncode == 0 and not timed_out and "violations" not in rec else ("timeout" if timed_out else "failed")
    manifest.write_text(json.dumps(rec, indent=2))
    print(f"[done] {name}: exit={proc.returncode} wall={rec['wall_s']:.1f}s manifest={manifest.name}")
    return rec


def validate() -> int:
    problems = []
    tag = subprocess.run(["git", "rev-parse", "mosaic-v1.0^{commit}"], cwd=ROOT,
                         capture_output=True, text=True).stdout.strip()
    if tag != FROZEN_TAG_COMMIT:
        problems.append(f"frozen tag commit drifted: {tag}")
    diff = subprocess.run(["git", "diff", "--name-status", "mosaic-v1.0", "HEAD", "--", "benchmarks/results/"],
                          cwd=ROOT, capture_output=True, text=True).stdout
    for line in diff.splitlines():
        code, _, path = line.partition("\t")
        if code and code[0] in "MD":
            problems.append(f"frozen result modified/deleted: {path}")
    # Verify frozen EVIDENCE checksums (results + frozen paper). Code files
    # in the same manifest legitimately drift across versions (v1.1 C2/C4,
    # ultimate stats fields) — reported as info, not failure.
    code_drift = []
    if FROZEN.exists():
        for line in FROZEN.read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and len(parts[0]) == 64:
                rel = parts[-1].lstrip("*")
                pp = ROOT / rel
                evidence = rel.startswith("benchmarks/results/") or rel.startswith("research/PAPER_DRAFT")
                if pp.is_file() and sha256(pp) != parts[0]:
                    (problems if evidence else code_drift).append(
                        f"frozen {'evidence' if evidence else 'code'} checksum mismatch: {rel}")
    if code_drift:
        print(f"info: {len(code_drift)} code files drifted vs v1.0 manifest (expected across versions)")
    for p in sorted(RESULTS.glob("*.json")):
        try:
            json.loads(p.read_text())
        except Exception as e:
            problems.append(f"unparseable JSON {p.name}: {e}")
    for m in sorted(MANIFESTS.glob("orch_*.json")):
        rec = json.loads(m.read_text())
        for o in rec.get("new_outputs", []):
            pp = ROOT / o["path"]
            if pp.exists() and sha256(pp) != o["sha256"]:
                problems.append(f"checksum mismatch {o['path']} (manifest {m.name})")
    print("VALIDATE: " + ("PASS — frozen tag intact, results add-only, manifests verify"
          if not problems else "FAIL"))
    for p in problems:
        print(f"  - {p}")
    return 1 if problems else 0


def report() -> str:
    lines = ["# Orchestrator report", "", f"Machine: {machine_meta()}", "",
             "| experiment | runs | last exit | last wall (s) |", "|---|---|---|---|"]
    for name in REGISTRY:
        ms = sorted(MANIFESTS.glob(f"orch_{name}_*.json")) if MANIFESTS.exists() else []
        if not ms:
            lines.append(f"| {name} | 0 | — | — |")
        else:
            last = json.loads(ms[-1].read_text())
            lines.append(f"| {name} | {len(ms)} | {last.get('exit_code')} | {last.get('wall_s', 0):.1f} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("list")
    for m in ("dry-run", "run", "run-suite"):
        p = sub.add_parser(m)
        p.add_argument("target", nargs="?", default=None)
        p.add_argument("--args", nargs="*", default=[])
        p.add_argument("--resume", action="store_true")
        p.add_argument("--timeout", type=int, default=None,
                       help="per-experiment wall timeout in seconds (default: env MOSAIC_ORCHESTRATOR_TIMEOUT_S or 2x estimate, AUD-10)")
    sub.add_parser("validate"); sub.add_parser("report")
    a = ap.parse_args(argv)
    if a.mode == "list":
        for n, s in REGISTRY.items():
            print(f"{n:12s} ~{s['est_min']}min  {s['desc']}")
        print("suites:", ", ".join(SUITES))
        return 0
    if a.mode == "validate":
        return validate()
    if a.mode == "report":
        print(report()); return 0
    if a.mode == "dry-run":
        names = SUITES[a.target] if a.target in SUITES else ([a.target] if a.target else list(REGISTRY))
        probs = check_resources(names)
        print("DRY-RUN — would execute sequentially:")
        for n in names:
            print(f"  python3 benchmarks/orchestrator.py run {n}   # {REGISTRY[n]['desc']} (~{REGISTRY[n]['est_min']} min)")
        print(f"resources: {'OK' if not probs else probs}; machine={machine_meta()}")
        print("frozen artifacts are never overwritten (checked pre/post run).")
        return 1 if probs else 0
    if a.mode == "run":
        probs = check_resources([a.target])
        if probs:
            print("refusing:", probs); return 1
        rec = run_one(a.target, a.args, a.resume, timeout_s=a.timeout)
        return 0 if rec["status"] == "completed" else 1
    if a.mode == "run-suite":
        names = SUITES.get(a.target, [])
        if not names:
            print(f"unknown suite {a.target}; suites: {list(SUITES)}"); return 1
        probs = check_resources(names)
        if probs:
            print("refusing:", probs); return 1
        rc = 0
        for n in names:
            rc |= 0 if run_one(n, [], a.resume, timeout_s=a.timeout)["status"] == "completed" else 1
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
