"""ctypes wrapper for the AVX2 Q8_0 GEMV library."""
from __future__ import annotations

import ctypes
import platform
import pathlib
import subprocess

import numpy as np


def parse_cpu_features(text):
    """Lowercased whitespace-separated feature tokens (pure, testable)."""
    return {t.strip().lower() for t in str(text).replace("\n", " ").split()}


def detect_cpu_features():
    """Best-effort CPU feature text: macOS sysctl, Linux /proc/cpuinfo."""
    try:
        if platform.system() == "Darwin":
            # AVX2 is in leaf7_features, not cpu.features, on macOS.
            out = ""
            for key in ("machdep.cpu.features", "machdep.cpu.leaf7_features"):
                out += subprocess.run(["sysctl", "-n", key],
                                      capture_output=True, text=True, timeout=10).stdout + " "
            return out
        if pathlib.Path("/proc/cpuinfo").exists():
            for line in pathlib.Path("/proc/cpuinfo").read_text().splitlines():
                if line.lower().startswith("flags"):
                    return line.split(":", 1)[-1] if ":" in line else line
    except Exception:
        pass
    return ""


def require_simd(features=None, machine=None):
    """AUD-23: refuse cleanly (never SIGILL) without AVX2+F16C+FMA.

    The libq8 kernel is built -mavx2 -mf16c -mfma and is x86_64-only.
    Direct q8lib users (engine.py, baseline_check.py) previously bypassed
    the Session-level gate added in AUD-17. Fail-closed: unverifiable or
    non-x86_64 hosts are refused here (load would fail or SIGILL).
    """
    machine = (machine if machine is not None else platform.machine()).lower()
    if machine not in ("x86_64", "amd64"):
        raise RuntimeError(
            f"libq8 AVX2 kernel supports x86_64 only (machine={machine!r}); refusing to load")
    feats = parse_cpu_features(features if features is not None else detect_cpu_features())
    missing = [f for f in ("avx2", "f16c", "fma") if f not in feats]
    if missing:
        raise RuntimeError(
            f"libq8 kernel requires AVX2+F16C+FMA (missing: {', '.join(missing)}); "
            "refusing to load on this CPU")


require_simd()

_EXT = ".dylib" if platform.system() == "Darwin" else ".so"
_LIB = pathlib.Path(__file__).with_name("libq8" + _EXT)
lib = ctypes.CDLL(str(_LIB))

_F32P = ctypes.POINTER(ctypes.c_float)
_CP = ctypes.c_void_p

for _name in ("q8_gemv_fast", "q8_gemv_exact", "q8_gemv_fast_q4"):
    _fn = getattr(lib, _name)
    _fn.argtypes = [_CP, _F32P, ctypes.c_int, ctypes.c_int, _F32P]
    _fn.restype = None

lib.q8_gemv_batch.argtypes = [
    ctypes.POINTER(_CP),
    ctypes.POINTER(ctypes.c_int),
    ctypes.c_int,
    _F32P,
    ctypes.c_int,
    ctypes.POINTER(_F32P),
    ctypes.c_int,
]
lib.q8_gemv_batch.restype = None
lib.q8_gemv_batch_q4.argtypes = list(lib.q8_gemv_batch.argtypes)
lib.q8_gemv_batch_q4.restype = None
lib.q8_set_threads.argtypes = [ctypes.c_int]
lib.q8_set_threads.restype = None
lib.q8_threads.argtypes = []
lib.q8_threads.restype = ctypes.c_int


def set_threads(n: int = 0) -> int:
    """n<=0 -> auto (physical cores). Returns the effective thread count."""
    lib.q8_set_threads(int(n))
    return lib.q8_threads()


def threads() -> int:
    return lib.q8_threads()


def gemv(w_raw, x: np.ndarray, n: int, k: int, fast: bool = True) -> np.ndarray:
    x = np.ascontiguousarray(x, dtype=np.float32)
    out = np.empty(n, dtype=np.float32)
    fn = lib.q8_gemv_fast if fast else lib.q8_gemv_exact
    fn(
        ctypes.c_void_p(w_raw.ctypes.data),
        x.ctypes.data_as(_F32P),
        n,
        k,
        out.ctypes.data_as(_F32P),
    )
    return out


def gemv_batch(ws, x: np.ndarray, k: int, fast: bool = True) -> list[np.ndarray]:
    """Run several Q8_0 matrices that share the same x in one dispatch.

    ws: list of (raw_weights, n_rows). Returns one float32 output per matrix.
    """
    x = np.ascontiguousarray(x, dtype=np.float32)
    nt = len(ws)
    w_arr = (_CP * nt)(*[ctypes.c_void_p(w.ctypes.data) for w, _ in ws])
    n_arr = (ctypes.c_int * nt)(*[n for _, n in ws])
    outs = [np.empty(n, dtype=np.float32) for _, n in ws]
    o_arr = (_F32P * nt)(*[o.ctypes.data_as(_F32P) for o in outs])
    lib.q8_gemv_batch(w_arr, n_arr, nt, x.ctypes.data_as(_F32P), k, o_arr, int(fast))
    return outs


# ---------------------------------------------------------------------------
# Full C decode path: q8_ctx (single-token forward in native code).
# ---------------------------------------------------------------------------
lib.q8_ctx_create.argtypes = [ctypes.c_int] * 7 + [ctypes.c_float, ctypes.c_float, ctypes.c_int]
lib.q8_ctx_create.restype = _CP
lib.q8_ctx_free.argtypes = [_CP]
lib.q8_ctx_free.restype = None
lib.q8_ctx_set_layer.argtypes = (
    [_CP, ctypes.c_int]
    + [_CP] * 7
    + [_F32P] * 7
    + [ctypes.c_int] * 4
    + [_F32P] * 2
)
lib.q8_ctx_set_layer.restype = None
lib.q8_ctx_set_embed.argtypes = [_CP, _CP, _CP, _F32P]
lib.q8_ctx_set_embed.restype = None
lib.q8_ctx_set_wtype.argtypes = [_CP, ctypes.c_int]
lib.q8_ctx_set_wtype.restype = None
lib.q8_ctx_reset.argtypes = [_CP]
lib.q8_ctx_reset.restype = None
lib.q8_forward.argtypes = [_CP, ctypes.c_int, ctypes.c_int]
lib.q8_forward.restype = ctypes.c_int
lib.q8_ctx_logits.argtypes = [_CP]
lib.q8_ctx_logits.restype = _F32P
lib.q8_forward_batch.argtypes = [_CP, ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
lib.q8_forward_batch.restype = ctypes.c_int
lib.q8_ctx_logits_batch.argtypes = [_CP, ctypes.c_int]
lib.q8_ctx_logits_batch.restype = _F32P
lib.q8_ctx_set_len.argtypes = [_CP, ctypes.c_int]
lib.q8_ctx_set_len.restype = None
lib.q8_ctx_len.argtypes = [_CP]
lib.q8_ctx_len.restype = ctypes.c_int
# MOSAIC PATCH: KV-cache accessors (see vendor/torchless/README_PATCH.md).
lib.q8_ctx_kcache.argtypes = [_CP, ctypes.c_int]
lib.q8_ctx_kcache.restype = _F32P
lib.q8_ctx_vcache.argtypes = [_CP, ctypes.c_int]
lib.q8_ctx_vcache.restype = _F32P
lib.q8_ctx_kv_dim_get.argtypes = [_CP]
lib.q8_ctx_kv_dim_get.restype = ctypes.c_int
lib.q8_ctx_capacity_get.argtypes = [_CP]
lib.q8_ctx_capacity_get.restype = ctypes.c_int
lib.q8_ctx_n_layers_get.argtypes = [_CP]
lib.q8_ctx_n_layers_get.restype = ctypes.c_int


class Fwd:
    """Native single-token decoder. Build from a torchless Model."""

    def __init__(self, model, cap: int = 2048):
        g = model.g
        self.model = model
        self.n_vocab = model.n_vocab
        self.ctx = lib.q8_ctx_create(
            model.n_embd, model.n_heads, model.n_kv, model.n_rot,
            model.n_vocab, model.block_count, model.n_ff,
            float(model.eps), float(model.freq_base), int(cap),
        )
        if not self.ctx:
            raise RuntimeError("q8_ctx_create failed")
        self._keep = []  # keep numpy buffers alive
        # Weight type: the native kernel has one Q8_0 path and one Q4_0 path.
        # Every matrix must use the same type (the GGUF files we target do).
        wt = g.tensors["token_embd.weight"]["type"]
        wq = g.tensors["blk.0.attn_q.weight"]["type"]
        if "output.weight" in g.tensors:
            wo = g.tensors["output.weight"]["type"]
        else:
            wo = wt
        if wt == wq == wo == "Q4_0":
            self.wtype = 1
        elif wt == wq == wo == "Q8_0":
            self.wtype = 0
        else:
            raise ValueError(
                "Fwd needs a uniform Q8_0 or Q4_0 model; got "
                f"token_embd={wt}, attn_q={wq}, output={wo}"
            )
        lib.q8_ctx_set_wtype(self.ctx, self.wtype)

        tok = g.raw("token_embd.weight")
        outw = g.raw("output.weight") if "output.weight" in g.tensors else tok
        outn = g.dequant("output_norm.weight").astype(np.float32)
        self._keep += [tok, outw, outn]
        lib.q8_ctx_set_embed(self.ctx, ctypes.c_void_p(tok.ctypes.data),
                             ctypes.c_void_p(outw.ctypes.data),
                             outn.ctypes.data_as(_F32P))
        for i in range(model.block_count):
            pre = f"blk.{i}."
            ws = [g.raw(pre + n) for n in (
                "attn_q.weight", "attn_k.weight", "attn_v.weight", "attn_output.weight",
                "ffn_gate.weight", "ffn_up.weight", "ffn_down.weight")]
            biases = []
            for n in ("attn_q.bias", "attn_k.bias", "attn_v.bias", "attn_output.bias",
                      "ffn_gate.bias", "ffn_up.bias", "ffn_down.bias"):
                info = g.tensors.get(pre + n)
                if info is None:
                    biases.append(None)
                else:
                    b = g.raw(pre + n)
                    biases.append(np.frombuffer(b, dtype="<f4").astype(np.float32))
            # Norms are F32 and tiny; read them from the mmap so a lazy Model
            # (no fp32 weight materialization) still works.
            norms = [np.ascontiguousarray(g.dequant(pre + "attn_norm.weight"), dtype=np.float32),
                     np.ascontiguousarray(g.dequant(pre + "ffn_norm.weight"), dtype=np.float32)]
            self._keep += ws + norms + [b for b in biases if b is not None]
            nq = g.tensors[pre + "attn_q.weight"]["shape"][0]
            nk = g.tensors[pre + "attn_k.weight"]["shape"][0]
            nv = g.tensors[pre + "attn_v.weight"]["shape"][0]
            nff = g.tensors[pre + "ffn_gate.weight"]["shape"][0]

            def _b(b):
                return None if b is None else b.ctypes.data_as(_F32P)

            lib.q8_ctx_set_layer(
                self.ctx, i,
                *[ctypes.c_void_p(w.ctypes.data) for w in ws],
                *[_b(b) for b in biases],
                nq, nk, nv, nff,
                norms[0].ctypes.data_as(_F32P),
                norms[1].ctypes.data_as(_F32P),
            )

    def reset(self):
        lib.q8_ctx_reset(self.ctx)

    def step(self, token: int, pos: int) -> int:
        return lib.q8_forward(self.ctx, int(token), int(pos))

    def forward_batch(self, tokens: list[int], pos: int) -> int:
        """Run B tokens at positions pos..pos+B-1 in one weight pass."""
        arr = (ctypes.c_int * len(tokens))(*[int(t) for t in tokens])
        return lib.q8_forward_batch(self.ctx, arr, int(pos), len(tokens))

    def logits_batch(self, i: int) -> np.ndarray:
        p = lib.q8_ctx_logits_batch(self.ctx, int(i))
        return np.ctypeslib.as_array(p, shape=(self.n_vocab,))

    def set_len(self, n: int) -> None:
        lib.q8_ctx_set_len(self.ctx, int(n))

    def length(self) -> int:
        return lib.q8_ctx_len(self.ctx)

    # MOSAIC PATCH accessors -------------------------------------------------
    def kv_dim(self) -> int:
        return lib.q8_ctx_kv_dim_get(self.ctx)

    def capacity(self) -> int:
        return lib.q8_ctx_capacity_get(self.ctx)

    def n_layers_ctx(self) -> int:
        return lib.q8_ctx_n_layers_get(self.ctx)

    def kcache_array(self, layer: int, cap: int, kv_dim: int):
        """Writable numpy view of layer K cache [cap][kv_dim] (no copy)."""
        p = lib.q8_ctx_kcache(self.ctx, int(layer))
        return np.ctypeslib.as_array(p, shape=(cap, kv_dim))

    def vcache_array(self, layer: int, cap: int, kv_dim: int):
        p = lib.q8_ctx_vcache(self.ctx, int(layer))
        return np.ctypeslib.as_array(p, shape=(cap, kv_dim))

    def logits(self) -> np.ndarray:
        p = lib.q8_ctx_logits(self.ctx)
        return np.ctypeslib.as_array(p, shape=(self.n_vocab,))
