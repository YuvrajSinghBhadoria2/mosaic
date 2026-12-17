"""MOSAIC2-TRACE-v1 generator (EXPERIMENT_PLAN §4).

Deterministic trace: 8 sessions (I1-I4 interactive, B1-B4 batch), 14 turns
each = 112 requests. Interactive prompts alternate 192/448 tokens (fixed
session start -> turn t+1 prompt extends/shrinks the same prefix, high
reuse); Batch prompts 896 tokens with start advancing 4096 chars/turn
(low reuse). Deviation note: plan §4.2 says interactive offset advances
512 chars/turn; a moving start would destroy prefix reuse, so interactive
start is fixed and length alternation realizes the overlap intent
(documented in plan §13 at freeze). Prompts are built from
benchmarks/data/pride_and_prejudice.txt with a "[Session <id> <class>] "
prefix counted in the token target; exact token counts asserted via the
llama tokenizer.

Usage: python3 benchmarks/mosaic2_trace.py [--out <manifest.json>]
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
SRC = ROOT / "benchmarks" / "data" / "pride_and_prejudice.txt"
MODEL = pathlib.Path.home() / "open-discovery/torchless/models/smollm2-135m-q8_0.gguf"

SESSIONS = [("I1", "interactive"), ("B1", "batch"), ("I2", "interactive"), ("B2", "batch"),
            ("I3", "interactive"), ("B3", "batch"), ("I4", "interactive"), ("B4", "batch")]
BASES = {"I1": 0, "I2": 50_000, "I3": 100_000, "I4": 150_000,
         "B1": 200_000, "B2": 300_000, "B3": 400_000, "B4": 500_000}
PHASES = [  # (name, turns, level, budget_frac)
    ("W", (1, 2), 0.0, 1.0), ("A", (3, 4), 0.0, 1.0), ("B", (5, 6), 0.35, 0.72),
    ("C", (7, 8), 0.70, 0.44), ("D", (9, 10), 0.35, 0.72), ("E", (11, 12), 0.70, 0.44),
    ("F", (13, 14), 0.0, 1.0),
]


def phase_for_turn(turn):
    for name, turns, level, frac in PHASES:
        if turn in turns:
            return name, level, frac
    raise ValueError(turn)


def build_prompt(be, prefix, source, start, target_tokens):
    """prefix + source[start:...] extended to exactly target_tokens tokens."""
    n = len(source)
    chars = target_tokens * 2
    while True:
        text = prefix + "".join(source[(start + i) % n] for i in range(chars))
        c = len(be.tokenize(text))
        if c >= target_tokens:
            break
        chars = int(chars * target_tokens / max(1, c)) + 64
    lo, hi = 0, chars  # find smallest hi with count>=target; count steps 0/1 per char
    while lo < hi:
        mid = (lo + hi) // 2
        t = prefix + "".join(source[(start + i) % n] for i in range(mid))
        if len(be.tokenize(t)) < target_tokens:
            lo = mid + 1
        else:
            hi = mid
    text = prefix + "".join(source[(start + i) % n] for i in range(lo))
    got = len(be.tokenize(text))
    assert got == target_tokens, f"token target {target_tokens} got {got}"
    return text


def generate():
    from llamacpp_backend import LlamaCppBackend
    source = SRC.read_text(encoding="utf-8", errors="ignore")
    be = LlamaCppBackend(str(MODEL), n_ctx=2048, threads=1, tokens_per_block=8, kv_mmap=True)
    try:
        reqs = []
        idx = 0
        for turn in range(1, 15):
            phase, level, frac = phase_for_turn(turn)
            for sid, cls in SESSIONS:
                idx += 1
                if cls == "interactive":
                    target = 192 if turn % 2 == 1 else 448
                    max_tok, start = 16, BASES[sid]
                else:
                    target, max_tok = 896, 32
                    start = BASES[sid] + (turn - 1) * 4096
                prefix = f"[Session {sid} {cls}] "
                text = build_prompt(be, prefix, source, start, target)
                reqs.append({
                    "request_id": f"{sid}-t{turn:02d}", "trace_index": idx,
                    "session_id": sid, "slo_class": cls, "turn": turn, "phase": phase,
                    "pressure_level": level, "budget_frac": frac, "max_tokens": max_tok,
                    "prompt_tokens": target, "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "prompt": text})
        assert len(reqs) == 112
        return {"trace": "MOSAIC2-TRACE-v1", "source_file": str(SRC.relative_to(ROOT)),
                "source_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
                "model": str(MODEL), "phases": [{"name": p[0], "turns": list(p[1]), "level": p[2], "budget_frac": p[3]} for p in PHASES],
                "requests": reqs}
    finally:
        be.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "benchmarks" / "manifests" / "mosaic2_trace_v1.json"))
    a = ap.parse_args()
    man = generate()
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(man, indent=1))
    print(f"wrote {a.out}: 112 requests, "
          f"I tokens={sorted({r['prompt_tokens'] for r in man['requests'] if r['slo_class']=='interactive'})}, "
          f"B tokens={sorted({r['prompt_tokens'] for r in man['requests'] if r['slo_class']=='batch'})}")
