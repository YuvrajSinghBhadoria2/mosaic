"""Adapter + stats smoke (ultimate-completion):
1) TorchlessBackend produces identical greedy tokens to direct Session.
2) LlamaCppBackendStub refuses honestly (NotImplementedError).
3) stats JSON exposes residency fields (ram_utilization, tier_*_bytes,
   decisions alias) with sane values.
Reproducible: python3 benchmarks/smoke_adapter.py"""
from __future__ import annotations
import json, pathlib, sys
sys.path.insert(0, "vendor/torchless"); sys.path.insert(0, "python"); sys.path.insert(0, "benchmarks")
from backend_adapter import TorchlessBackend, LlamaCppBackendStub
from mosaic_driver import Session, tokenize, MODEL_135M

ids = tokenize(MODEL_135M, "The history of the railway began in the early nineteenth century. " * 4)[:128]

# direct session reference
s = Session(MODEL_135M, cap=2048, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/smoke_ref")
try:
    s.new_sequence(0, ids); s.prefill(0)
    ref = []
    cur = int(s.fwd.logits().argmax())
    for i in range(8):
        ref.append(cur)
        s.fwd.step(cur, 128 + i); cur = int(s.fwd.logits().argmax())
    st = s.stats()
finally:
    s.close()

fields = ["ram_utilization", "tier_ram_bytes", "tier_comp_bytes", "tier_ssd_bytes",
          "tier_drop_bytes", "decisions", " decisions"]
present = {k: (k in st) for k in fields}
sane = (0.0 <= st.get("ram_utilization", -1) <= 1.0
        and st.get("tier_ram_bytes", -1) >= 0 and st.get("decisions") == st.get(" decisions"))

b = TorchlessBackend(MODEL_135M, cap=2048, threads=4, tokens_per_block=16, ssd_dir="build/exp_ssd/smoke_adp")
try:
    b.load(MODEL_135M)
    b.prefill(0, ids)
    got = []
    cur = int(max(range(len(l := b.current_logits())), key=l.__getitem__))
    for i in range(8):
        got.append(cur)
        l = b.step(cur, 128 + i); cur = int(max(range(len(l)), key=l.__getitem__))
    assert b.kv_dim == 192 and b.n_layers == 30, (b.kv_dim, b.n_layers)
    K, V = b.get_kv_block(0, 0); assert K.shape == (16, 192) and V.shape == (16, 192)
finally:
    b.close()

try:
    LlamaCppBackendStub()
    stub_ok = False
except NotImplementedError:
    stub_ok = True

out = {"adapter_tokens_match_ref": got == ref, "ref_first8": ref, "adapter_first8": got,
       "stats_fields_present": present, "stats_sane": bool(sane), "llamacpp_stub_refuses": stub_ok,
       "kv_dim": 192, "n_layers": 30}
print(json.dumps(out, indent=1))
assert out["adapter_tokens_match_ref"] and stub_ok and sane and all(present.values()), out
import time as _t
pathlib.Path(f"benchmarks/results/smoke_adapter_{_t.strftime('%Y%m%d_%H%M%S')}.json").write_text(json.dumps(out, indent=2))
print("SMOKE PASS")
