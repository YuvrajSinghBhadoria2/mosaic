"""RES-03 diagnostic (CORRECTION 2026-12-14: total wall = prefill0 128.4s + makespan 127.6s (incl. prefill1 92.8s) = 256.0s/rep, not ~350s; excl-prefill makespan ~34.8s): phase timing for ONE full-size adaptive workload rep.
Mirrors exp_workload_shift.run_once (adaptive, budget trace ample/tight/ample)
with per-quantum prints. Labelled diagnostic, not a protocol reproduction."""
import os, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor" / "torchless")); sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "benchmarks"))
from mosaic_driver import Session, tokenize, MODEL_135M
from exp_workload_shift import PARA_A, PARA_B

model = os.environ.get("MOSAIC_MODEL", MODEL_135M)
prompts = [tokenize(model, PARA_A * 24), tokenize(model, PARA_B * 24)]
print("prompt token counts:", [len(p) for p in prompts], flush=True)
total_kv = sum(len(p) + 32 for p in prompts) * 30 * 192 * 2 * 4
budget_trace = [2.0, 2.0, 0.30, 0.30, 0.30, 0.30, 2.0, 2.0]
s = Session(model, cap=4096, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/res03_diag")
try:
    for seq, ids in enumerate(prompts): s.new_sequence(seq, ids)
    t0 = time.perf_counter(); s.prefill(0); print(f"prefill0: {time.perf_counter()-t0:.1f}s", flush=True)
    generated = {0: [], 1: []}; remaining = {0: 32, 1: 32}; cur, other = 0, 1; switch_idx = 0
    prefilled = {0}; t_start = time.perf_counter()
    while remaining[0] > 0 or remaining[1] > 0:
        frac = budget_trace[switch_idx] if switch_idx < len(budget_trace) else budget_trace[-1]
        s.set_budget(int(total_kv * frac))
        if remaining[cur] > 0:
            t0 = time.perf_counter()
            for _ in range(min(8, remaining[cur])):
                tok, _ = s.step_generated(cur); generated[cur].append(tok); remaining[cur] -= 1
            print(f"quanta seq{cur} gen8: {time.perf_counter()-t0:.1f}s (switch_idx={switch_idx} frac={frac})", flush=True)
        if remaining[other] > 0:
            t0 = time.perf_counter(); rec = s.switch_to(other, "adaptive")
            print(f"switch->{other}: {time.perf_counter()-t0:.1f}s snap={rec.get('snapshot_s',0):.1f} place={rec.get('place_s',0):.1f} restore={rec.get('restore_s',0):.1f} placed={rec.get('placed')}", flush=True)
            if other not in prefilled:
                t0 = time.perf_counter(); s.prefill(other); prefilled.add(other)
                print(f"prefill{other}: {time.perf_counter()-t0:.1f}s", flush=True)
            switch_idx += 1; cur, other = other, cur
        else:
            break
    print(f"TOTAL makespan={time.perf_counter()-t_start:.1f}s generated0={generated[0][:8]}...", flush=True)
finally:
    s.close()
