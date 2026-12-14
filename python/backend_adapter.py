"""MOSAIC backend adapter layer (ultimate-completion).

One documented interface (`Backend`) with:
- `TorchlessBackend`: the VERIFIED backend. Wraps the vendored Torchless
  engine via `mosaic_driver.Session` (additive KV-accessor patch only).
  Verified: SmolLM2-135M + 1.7B Q8_0 on macOS x86_64 AVX2+F16C+FMA,
  token-exact tier round-trips, oracle parity 12/12.
- `LlamaCppBackend`: NOT implemented (honest stub). llama.cpp/ggml exposes
  no stable public KV-cache block accessor matching MOSAIC's
  (seq, layer, token_range) block abstraction; building one is a separate
  engineering project (see research/FINAL_BACKEND_COMPATIBILITY.md).
  Instantiating it raises NotImplementedError rather than faking support.

Layout contract (Torchless verified path): KV stored per layer as
[capacity, kv_dim] FP32 K and V arrays; MOSAIC blocks are
(seq, layer, token_range) slices. GQA is handled because Torchless exposes
post-projection K/V at kv_dim = n_kv_heads * head_dim (135M: 3*64=192;
verified by driver init from GGUF header, never assumed).
"""
from __future__ import annotations
import abc


class Backend(abc.ABC):
    """Minimal contract a MOSAIC backend must satisfy. Anything not listed
    here (batching, sampling, streaming) is explicitly out of scope."""

    @abc.abstractmethod
    def load(self, model_path: str) -> None:
        """Load GGUF model; must expose n_layers/kv_dim from the header."""

    @abc.abstractmethod
    def prefill(self, seq: int, token_ids: list[int]) -> None:
        """Prefill a sequence; afterwards KV blocks are snapshot-able."""

    @abc.abstractmethod
    def step(self, token_id: int, pos: int) -> list[int]:
        """One decode step; returns logits (caller argmaxes)."""

    @abc.abstractmethod
    def get_kv_block(self, layer: int, block_idx: int) -> tuple:
        """Return (K, V) FP32 arrays for one block (tokens_per_block rows)."""

    @abc.abstractmethod
    def set_kv_block(self, layer: int, block_idx: int, K, V) -> None:
        """Write (K, V) FP32 arrays into the live cache window."""

    @property
    @abc.abstractmethod
    def kv_dim(self) -> int:
        """Per-token K (and V) width in floats: n_kv_heads * head_dim."""

    @property
    @abc.abstractmethod
    def n_layers(self) -> int:
        """Transformer layer count from the model header."""


class TorchlessBackend(Backend):
    """Verified adapter over mosaic_driver.Session (single sequence per
    context — a documented Torchless limitation; multi-request experiments
    use interleaved sequence switching, i.e. preemption model)."""

    def __init__(self, model_path: str, cap: int = 4096, threads: int = 4,
                 tokens_per_block: int = 64, ssd_dir: str = "build/exp_ssd/adapter"):
        import sys, pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / "vendor" / "torchless"))
        sys.path.insert(0, str(root / "python"))
        from mosaic_driver import Session  # noqa: PLC0415
        self._session_cls = Session
        self.model_path, self.cap, self.threads = model_path, cap, threads
        self.tokens_per_block, self.ssd_dir = tokens_per_block, ssd_dir
        self._session = None

    def load(self, model_path: str) -> None:
        self.model_path = model_path
        self._session = self._session_cls(model_path, cap=self.cap, threads=self.threads,
                                          tokens_per_block=self.tokens_per_block,
                                          ssd_dir=self.ssd_dir)

    def _s(self):
        if self._session is None:
            self.load(self.model_path)
        return self._session

    def prefill(self, seq: int, token_ids: list[int]) -> None:
        s = self._s(); s.new_sequence(seq, token_ids); s.prefill(seq)

    def step(self, token_id: int, pos: int) -> list[int]:
        s = self._s(); s.fwd.step(int(token_id), int(pos)); return s.fwd.logits().tolist()

    def current_logits(self) -> list[int]:
        """Logits at the current position without advancing (Torchless-only
        convenience; not part of the minimal ABC since llama.cpp exposes
        sampler logits only post-step)."""
        return self._s().fwd.logits().tolist()

    def get_kv_block(self, layer: int, block_idx: int) -> tuple:
        import numpy as np  # noqa: PLC0415
        s = self._s(); tpb = s.tokens_per_block
        K = s.fwd.kcache_array(layer, s.cap, s.kv_dim)[block_idx * tpb:(block_idx + 1) * tpb].copy()
        V = s.fwd.vcache_array(layer, s.cap, s.kv_dim)[block_idx * tpb:(block_idx + 1) * tpb].copy()
        return K, V

    def set_kv_block(self, layer: int, block_idx: int, K, V) -> None:
        s = self._s(); tpb = s.tokens_per_block
        s.fwd.kcache_array(layer, s.cap, s.kv_dim)[block_idx * tpb:(block_idx + 1) * tpb] = K
        s.fwd.vcache_array(layer, s.cap, s.kv_dim)[block_idx * tpb:(block_idx + 1) * tpb] = V

    @property
    def kv_dim(self) -> int:
        return self._s().kv_dim

    @property
    def n_layers(self) -> int:
        return self._s().n_layers

    def close(self) -> None:
        if self._session is not None:
            self._session.close(); self._session = None


class LlamaCppBackendStub(Backend):
    """V1.1 honest stub — SUPERSEDED in V2 by python/llamacpp_backend.py
    (real integration via research/llamacpp_kv_accessor.patch). Kept so
    v1.1 imports/references stay valid; import the V2 class for real use.
    Original stub rationale: no verified ggml KV accessor existed in this repo.
    See research/FINAL_BACKEND_COMPATIBILITY.md for the porting requirements
    (stable per-(layer, token_range) KV read/write, GQA layout translation,
    token-exactness oracle) that must be met before this can be enabled."""

    def __init__(self, *a, **k):
        raise NotImplementedError(
            "llama.cpp backend stub is not implemented/verified in MOSAIC v1.x; "
            "use TorchlessBackend or python/llamacpp_backend.py LlamaCppBackend (V2)")

    # abstractmethod plumbing unreachable after __init__ raises; declared
    # so the class documents the same contract.
    def load(self, model_path: str) -> None: raise NotImplementedError  # pragma: no cover
    def prefill(self, seq: int, token_ids: list[int]) -> None: raise NotImplementedError  # pragma: no cover
    def step(self, token_id: int, pos: int) -> list[int]: raise NotImplementedError  # pragma: no cover
    def get_kv_block(self, layer: int, block_idx: int) -> tuple: raise NotImplementedError  # pragma: no cover
    def set_kv_block(self, layer: int, block_idx: int, K, V) -> None: raise NotImplementedError  # pragma: no cover
    @property
    def kv_dim(self) -> int: raise NotImplementedError  # pragma: no cover
    @property
    def n_layers(self) -> int: raise NotImplementedError  # pragma: no cover


# Deprecated alias (AUD-04): name kept only for backward compat; prefer LlamaCppBackendStub.
LlamaCppBackend = LlamaCppBackendStub
