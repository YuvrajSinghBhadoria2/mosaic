"""MOSAIC llama.cpp backend (V2) — REAL integration via a minimal,
isolated upstream patch (research/llamacpp_kv_accessor.patch).

Requires a llama.cpp build with the patch applied (adds
llama_kv_copy_out/in to the public API; default-unsupported virtuals on
llama_memory_i, overridden only in llama_kv_cache). Build:
  cmake -S ~/open-discovery/llama.cpp -B ~/open-discovery/llama.cpp/build \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_SERVER=OFF \
    -DLLAMA_BUILD_APP=OFF -DLLAMA_BUILD_COMMON=OFF -DGGML_METAL=OFF -DGGML_BLAS=OFF
Library path: $MOSAIC_LLAMA_LIB or ~/open-discovery/llama.cpp/build/bin/libllama.dylib

Verified scope (this repo): single sequence (n_seq_max=1), F32 K/V cache,
flash-attention disabled, unified KV cache (llama_kv_cache). Other memory
types return unsupported from copy_out/in -> callers must fall back to
recompute-only and say so. Raw KV is post-RoPE (as stored by llama.cpp);
copy out/in is byte-exact, so no re-encoding is needed.
"""
from __future__ import annotations
import ctypes, os, pathlib
import numpy as np

from backend_adapter import Backend

import glob as _glob
_cands = _glob.glob(str(pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.dylib")) + \
    _glob.glob(str(pathlib.Path.home() / "open-discovery/llama.cpp/build/bin/libllama.so"))
_DEFAULT_LIB = pathlib.Path(_cands[0]) if _cands else pathlib.Path("~/open-discovery/llama.cpp/build/bin/libllama.dylib").expanduser()
GGML_TYPE_F32 = 0
LLAMA_FLASH_ATTN_TYPE_DISABLED = 0


def _load_lib():
    path = os.environ.get("MOSAIC_LLAMA_LIB", str(_DEFAULT_LIB))
    lib = ctypes.CDLL(path)
    return lib


class LlamaCppCounts:
    pass


class _Batch(ctypes.Structure):
    """Exact llama_batch layout (include/llama.h). llama_batch_init RETURNS
    BY VALUE — holding it as a pointer crashes."""
    _fields_ = [
        ("n_tokens", ctypes.c_int32), ("token", ctypes.POINTER(ctypes.c_int32)),
        ("embd", ctypes.POINTER(ctypes.c_float)), ("pos", ctypes.POINTER(ctypes.c_int32)),
        ("n_seq_id", ctypes.POINTER(ctypes.c_int32)),
        ("seq_id", ctypes.POINTER(ctypes.POINTER(ctypes.c_int32))),
        ("logits", ctypes.POINTER(ctypes.c_int8)),
    ]


class _ModelParams(ctypes.Structure):
    """Exact llama_model_params layout (include/llama.h @ 76f186d). Passed
    BY VALUE to llama_model_load_from_file — pointer passing crashes."""
    _fields_ = [
        ("devices", ctypes.c_void_p), ("tensor_buft_overrides", ctypes.c_void_p),
        ("n_gpu_layers", ctypes.c_int32), ("split_mode", ctypes.c_int), ("load_mode", ctypes.c_int),
        ("lazy_mode", ctypes.c_int), ("main_gpu", ctypes.c_int32), ("tensor_split", ctypes.c_void_p),
        ("progress_callback", ctypes.c_void_p), ("progress_callback_user_data", ctypes.c_void_p),
        ("kv_overrides", ctypes.c_void_p), ("vocab_only", ctypes.c_bool), ("check_tensors", ctypes.c_bool),
        ("use_extra_bufts", ctypes.c_bool), ("no_host", ctypes.c_bool), ("no_alloc", ctypes.c_bool),
        ("load_mtp", ctypes.c_bool),
    ]


class _CtxParams(ctypes.Structure):
    """Exact llama_context_params layout (include/llama.h @ 76f186d)."""
    _fields_ = [
        ("n_ctx", ctypes.c_uint32), ("n_batch", ctypes.c_uint32), ("n_ubatch", ctypes.c_uint32),
        ("n_seq_max", ctypes.c_uint32), ("n_rs_seq", ctypes.c_uint32), ("n_outputs_max", ctypes.c_uint32),
        ("n_outputs_max_per_seq", ctypes.c_uint32), ("n_threads", ctypes.c_int32),
        ("n_threads_batch", ctypes.c_int32), ("ctx_type", ctypes.c_int), ("rope_scaling_type", ctypes.c_int),
        ("pooling_type", ctypes.c_int), ("attention_type", ctypes.c_int), ("flash_attn_type", ctypes.c_int),
        ("rope_freq_base", ctypes.c_float), ("rope_freq_scale", ctypes.c_float),
        ("yarn_ext_factor", ctypes.c_float), ("yarn_attn_factor", ctypes.c_float),
        ("yarn_beta_fast", ctypes.c_float), ("yarn_beta_slow", ctypes.c_float),
        ("yarn_orig_ctx", ctypes.c_uint32), ("cb_eval", ctypes.c_void_p), ("cb_eval_user_data", ctypes.c_void_p),
        ("type_k", ctypes.c_int), ("type_v", ctypes.c_int), ("moe_cache_cpu_share", ctypes.c_float),
        ("abort_callback", ctypes.c_void_p), ("abort_callback_data", ctypes.c_void_p),
        ("embeddings", ctypes.c_bool), ("offload_kqv", ctypes.c_bool), ("no_perf", ctypes.c_bool),
        ("op_offload", ctypes.c_bool), ("swa_full", ctypes.c_bool), ("kv_unified", ctypes.c_bool),
        ("samplers", ctypes.c_void_p), ("ctx_other", ctypes.c_void_p),
    ]


class LlamaCppBackend(Backend):
    """Genuine llama.cpp backend (replaces the v1.1 honest stub — the stub
    class in backend_adapter.py is retained for API compatibility history;
    import THIS class for real use)."""

    def __init__(self, model_path: str, n_ctx: int = 4096, n_threads: int = 4,
                 tokens_per_block: int = 64, lib_path: str | None = None, threads: int | None = None,
                 kv_mmap: bool = False, n_seq_max: int = 1):
        if threads is not None:
            n_threads = threads
        # buft is chosen at context creation via env; MUST set/unset per
        # instance (process-global env) right before llama_init_from_model.
        if kv_mmap:
            os.environ["MOSAIC_KV_MMAP"] = "1"
        else:
            os.environ.pop("MOSAIC_KV_MMAP", None)
        self.model_path = model_path
        self.n_ctx, self.n_threads = n_ctx, n_threads
        self.tokens_per_block = tokens_per_block
        self._lib = ctypes.CDLL(lib_path or os.environ.get("MOSAIC_LLAMA_LIB", str(_DEFAULT_LIB)))
        # ggml backend discovery searches the EXECUTABLE's directory (python),
        # not libllama's — explicitly load backends from libllama's dir first.
        _libdir = str(pathlib.Path(lib_path or os.environ.get("MOSAIC_LLAMA_LIB", str(_DEFAULT_LIB))).expanduser().parent)
        _ggml_cands = sorted(pathlib.Path(_libdir).glob("libggml.dylib")) + sorted(pathlib.Path(_libdir).glob("libggml.so"))
        if not _ggml_cands:
            raise RuntimeError(f"no libggml in {_libdir}")
        _ggml = ctypes.CDLL(str(_ggml_cands[0]))
        _ggml.ggml_backend_load_all_from_path.argtypes = [ctypes.c_char_p]
        _ggml.ggml_backend_load_all_from_path.restype = None
        _ggml.ggml_backend_load_all_from_path((_libdir + "/").encode())
        L = self._lib
        L.llama_backend_init.restype = None
        L.llama_model_load_from_file.restype = ctypes.c_void_p
        L.llama_model_load_from_file.argtypes = [ctypes.c_char_p, _ModelParams]
        L.llama_model_default_params.restype = _ModelParams
        L.llama_model_default_params.argtypes = []
        L.llama_init_from_model.restype = ctypes.c_void_p
        L.llama_init_from_model.argtypes = [ctypes.c_void_p, _CtxParams]
        L.llama_model_n_layer.argtypes = [ctypes.c_void_p]; L.llama_model_n_layer.restype = ctypes.c_int
        L.llama_model_n_head_kv.argtypes = [ctypes.c_void_p]; L.llama_model_n_head_kv.restype = ctypes.c_int
        L.llama_model_n_embd.argtypes = [ctypes.c_void_p]; L.llama_model_n_embd.restype = ctypes.c_int
        L.llama_model_n_head.argtypes = [ctypes.c_void_p]; L.llama_model_n_head.restype = ctypes.c_int
        L.llama_batch_init.restype = _Batch
        L.llama_batch_init.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
        L.llama_decode.argtypes = [ctypes.c_void_p, _Batch]; L.llama_decode.restype = ctypes.c_int
        L.llama_get_logits_ith.restype = ctypes.POINTER(ctypes.c_float)
        L.llama_get_logits_ith.argtypes = [ctypes.c_void_p, ctypes.c_int32]
        L.llama_model_get_vocab.restype = ctypes.c_void_p
        L.llama_model_get_vocab.argtypes = [ctypes.c_void_p]
        L.llama_tokenize.restype = ctypes.c_int
        L.llama_tokenize.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32,
                                    ctypes.POINTER(ctypes.c_int32), ctypes.c_int32, ctypes.c_bool, ctypes.c_bool]
        L.llama_vocab_n_tokens.argtypes = [ctypes.c_void_p]; L.llama_vocab_n_tokens.restype = ctypes.c_int
        # MOSAIC patch symbols
        L.llama_kv_copy_out.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                                        ctypes.c_int32, ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p]
        L.llama_kv_copy_out.restype = ctypes.c_bool
        L.llama_kv_copy_in.argtypes = list(L.llama_kv_copy_out.argtypes)
        L.llama_kv_copy_in.restype = ctypes.c_bool
        L.llama_kv_reclaim.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                                       ctypes.c_int32, ctypes.c_int32]
        L.llama_kv_reclaim.restype = ctypes.c_int64
        L.llama_backend_init()
        _mp = L.llama_model_default_params()
        _mp.n_gpu_layers = 0  # CPU-only (MOSAIC target; no GPU backend in scope)
        self._model = L.llama_model_load_from_file(model_path.encode(), _mp)
        if not self._model:
            raise RuntimeError(f"llama_model_load_from_file failed: {model_path}")
        self._n_layers = L.llama_model_n_layer(self._model)
        _ne, _nh, _nhk = L.llama_model_n_embd(self._model), L.llama_model_n_head(self._model), L.llama_model_n_head_kv(self._model)
        assert _nhk > 0 and _ne % _nh == 0, f"cannot derive kv_dim: n_embd={_ne} n_head={_nh} n_head_kv={_nhk}"
        self._kv_dim = _nhk * (_ne // _nh)
        L.llama_context_default_params.restype = _CtxParams
        L.llama_context_default_params.argtypes = []
        params = L.llama_context_default_params()
        params.n_ctx = n_ctx; params.n_batch = n_ctx; params.n_ubatch = 512
        params.n_seq_max = n_seq_max; params.n_threads = n_threads; params.n_threads_batch = n_threads
        self._n_seq_max = n_seq_max
        self._pos_per_seq: dict[int, int] = {}
        params.type_k = GGML_TYPE_F32; params.type_v = GGML_TYPE_F32
        params.offload_kqv = False  # CPU KV buffer (MOSAIC scope; no GPU backend)
        params.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED
        self._ctx = L.llama_init_from_model(self._model, params)
        if not self._ctx:
            raise RuntimeError("llama_init_from_model failed")
        self._batch_obj = L.llama_batch_init(1, 0, 1)
        # batch struct layout: n_tokens i32, token* i32, embd* f32, pos* i32,
        # n_seq_id i32, seq_id** i32, logits i8 — access via ctypes offsets
        self._pos = 0
        self._seq = (ctypes.c_int32 * 1)(0)
        self._seq_arr = (ctypes.POINTER(ctypes.c_int32) * 1)()
        self._seq_arr[0] = self._seq
        self._tok_buf = (ctypes.c_int32 * 1)()
        self._pos_buf = (ctypes.c_int32 * 1)()
        self._logits_buf = (ctypes.c_int8 * 1)(1)
        self._nseq_buf = (ctypes.c_int32 * 1)(1)

    # ---- Backend ABC -------------------------------------------------
    def load(self, model_path: str) -> None:
        raise NotImplementedError("LlamaCppBackend loads in __init__; load() is a no-op anchor")

    @property
    def kv_dim(self) -> int:
        return int(self._kv_dim)

    @property
    def n_layers(self) -> int:
        return int(self._n_layers)

    def tokenize(self, text: str, add_special: bool = False) -> list[int]:
        L = self._lib
        vocab = L.llama_model_get_vocab(self._model)
        cap = max(1024, len(text) * 4)
        buf = (ctypes.c_int32 * cap)()
        n = L.llama_tokenize(vocab, text.encode(), len(text.encode()), buf, cap, add_special, False)
        if n < 0:
            buf = (ctypes.c_int32 * (-n))()
            n = L.llama_tokenize(vocab, text.encode(), len(text.encode()), buf, -n, add_special, False)
        return list(buf[:n])

    def _decode_one(self, token: int, seq: int = 0) -> np.ndarray:
        L = self._lib
        batch = self._batch_obj
        pos = self._pos_per_seq.get(seq, 0)
        batch.n_tokens = 1
        batch.token[0] = token; batch.pos[0] = pos
        batch.n_seq_id[0] = 1; batch.seq_id[0][0] = seq; batch.logits[0] = 1
        rc = L.llama_decode(self._ctx, self._batch_obj)
        if rc != 0:
            raise RuntimeError(f"llama_decode failed rc={rc} pos={pos} seq={seq}")
        self._pos_per_seq[seq] = pos + 1
        self._pos = pos + 1  # legacy single-seq mirror
        logits_ptr = L.llama_get_logits_ith(self._ctx, 0)
        n_vocab = L.llama_vocab_n_tokens(L.llama_model_get_vocab(self._model))
        return np.ctypeslib.as_array(logits_ptr, shape=(n_vocab,)).copy()

    def prefill(self, seq: int, token_ids: list[int]) -> None:
        for tok in token_ids:
            self._decode_one(int(tok), seq=seq)

    def prefill_seq(self, seq: int, token_ids: list[int]) -> np.ndarray:
        """Batched prefill for one sequence (other seqs' cells untouched)."""
        L = self._lib
        n = len(token_ids)
        batch = L.llama_batch_init(n, 0, max(1, self._n_seq_max))
        batch.n_tokens = n
        base = self._pos_per_seq.get(seq, 0)
        for i, tok in enumerate(token_ids):
            batch.token[i] = int(tok); batch.pos[i] = base + i
            batch.n_seq_id[i] = 1; batch.seq_id[i][0] = seq
            batch.logits[i] = 1 if i == n - 1 else 0
        rc = L.llama_decode(self._ctx, batch)
        L.llama_batch_free.argtypes = [_Batch]; L.llama_batch_free.restype = None
        L.llama_batch_free(batch)
        if rc != 0:
            raise RuntimeError(f"prefill_seq decode failed rc={rc} seq={seq}")
        self._pos_per_seq[seq] = base + n
        logits_ptr = L.llama_get_logits_ith(self._ctx, n - 1)
        n_vocab = L.llama_vocab_n_tokens(L.llama_model_get_vocab(self._model))
        return np.ctypeslib.as_array(logits_ptr, shape=(n_vocab,)).copy()

    def step(self, token_id: int, pos: int, seq: int = 0) -> list[int]:
        assert pos == self._pos_per_seq.get(seq, 0), f"pos mismatch seq={seq}: caller {pos} backend {self._pos_per_seq.get(seq, 0)}"
        return self._decode_one(int(token_id), seq=seq).tolist()

    def position_of(self, seq: int = 0) -> int:
        return self._pos_per_seq.get(seq, 0)

    def current_logits(self) -> list[int]:
        raise NotImplementedError("llama.cpp exposes logits post-decode only; use step() return")

    def get_kv_block(self, layer: int, block_idx: int, seq: int = 0) -> tuple:
        tpb = self.tokens_per_block
        K = np.empty((tpb, self.kv_dim), dtype=np.float32)
        V = np.empty_like(K)
        ok = self._lib.llama_kv_copy_out(self._ctx, int(seq), int(layer), int(block_idx * tpb), int(tpb), int(self.kv_dim),
                                         K.ctypes.data_as(ctypes.c_void_p), V.ctypes.data_as(ctypes.c_void_p))
        if not ok:
            raise RuntimeError(f"llama_kv_copy_out unsupported/failed layer={layer} blk={block_idx}")
        return K, V

    def set_kv_block(self, layer: int, block_idx: int, K, V, seq: int = 0) -> None:
        tpb = self.tokens_per_block
        Ka = np.ascontiguousarray(K, dtype=np.float32); Va = np.ascontiguousarray(V, dtype=np.float32)
        ok = self._lib.llama_kv_copy_in(self._ctx, int(seq), int(layer), int(block_idx * tpb), int(tpb), int(self.kv_dim),
                                        Ka.ctypes.data_as(ctypes.c_void_p), Va.ctypes.data_as(ctypes.c_void_p))
        if not ok:
            raise RuntimeError(f"llama_kv_copy_in unsupported/failed layer={layer} blk={block_idx}")

    def reclaim_block(self, layer: int, block_idx: int, seq: int = 0) -> int:
        """munmap OS pages backing this block (KV must already be copied out).
        Returns bytes actually unmapped, or -1 if unsupported/invalid.
        Restoration: set_kv_block (copy_in) remaps pages before writing."""
        tpb = self.tokens_per_block
        return int(self._lib.llama_kv_reclaim(self._ctx, int(seq), int(layer), int(block_idx * tpb), int(tpb), int(self.kv_dim)))

    def prefill_batch(self, token_ids: list[int], seq: int = 0) -> np.ndarray:
        """Batched prefill (one llama_decode call; llama splits ubatches)."""
        L = self._lib
        n = len(token_ids)
        batch = L.llama_batch_init(n, 0, max(1, self._n_seq_max))
        batch.n_tokens = n
        for i, tok in enumerate(token_ids):
            batch.token[i] = int(tok); batch.pos[i] = self._pos_per_seq.get(seq, 0) + i
            batch.n_seq_id[i] = 1; batch.seq_id[i][0] = seq
            batch.logits[i] = 1 if i == n - 1 else 0
        rc = L.llama_decode(self._ctx, batch)
        L.llama_batch_free.argtypes = [_Batch]; L.llama_batch_free.restype = None
        L.llama_batch_free(batch)
        if rc != 0:
            raise RuntimeError(f"batched prefill decode failed rc={rc}")
        self._pos_per_seq[seq] = self._pos_per_seq.get(seq, 0) + n
        self._pos = self._pos_per_seq[seq]
        logits_ptr = L.llama_get_logits_ith(self._ctx, n - 1)
        n_vocab = L.llama_vocab_n_tokens(L.llama_model_get_vocab(self._model))
        return np.ctypeslib.as_array(logits_ptr, shape=(n_vocab,)).copy()

    # ---- helpers for the managed demo --------------------------------
    @property
    def position(self) -> int:
        return self._pos

    def snapshot_block(self, layer: int, block_idx: int) -> tuple:
        return self.get_kv_block(layer, block_idx)

    def close(self) -> None:
        L = self._lib
        if getattr(self, "_ctx", None):
            L.llama_free.argtypes = [ctypes.c_void_p]
            L.llama_free(ctypes.c_void_p(self._ctx)); self._ctx = None
        if getattr(self, "_model", None):
            L.llama_model_free.argtypes = [ctypes.c_void_p]
            L.llama_model_free(ctypes.c_void_p(self._model)); self._model = None
