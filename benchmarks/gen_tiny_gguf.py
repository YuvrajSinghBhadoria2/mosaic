"""Generate a tiny random-weight GGUF (llama arch) for CI/runtime tests.
Mechanics-identical KV geometry at small scale: n_layer=12, n_embd=256,
n_head=4, n_head_kv=2, head_dim=64 (kv_dim=128), vocab=4096, ctx_train=8192.
KV @8192 ctx = 12*128*8192*2*4B = 100.7MB (reclaimable subset >> noise).
Deterministic seed. Usage: python3 benchmarks/gen_tiny_gguf.py OUT.gguf [llamacpp_dir]
F16 weights. Token ids are fed raw by experiments (no tokenizer semantics needed,
but a minimal SPM vocab is written so the loader accepts the file)."""
from __future__ import annotations
import pathlib, sys
import numpy as np

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "build/tiny-llama.gguf"
    llama_dir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path.home() / "open-discovery/llama.cpp"
    sys.path.insert(0, str(llama_dir / "gguf-py"))
    import gguf  # noqa: PLC0415

    rng = np.random.default_rng(1234)
    NL, NE, NH, NKV, HD, VOCAB, NFF = 12, 256, 4, 2, 64, 4096, 1024
    FF = NFF

    def r(*shape, s=0.05):
        return (rng.standard_normal(shape) * s).astype(np.float16)

    w = gguf.GGUFWriter(out, arch="llama")
    w.add_name("mosaic-tiny-random")
    w.add_context_length(8192)
    w.add_embedding_length(NE)
    w.add_block_count(NL)
    w.add_feed_forward_length(FF)
    w.add_head_count(NH)
    w.add_head_count_kv(NKV)
    w.add_layer_norm_rms_eps(1e-5)
    w.add_rope_freq_base(500000.0)
    w.add_rope_dimension_count(HD)
    w.add_file_type(gguf.LlamaFileType.MOSTLY_F16)
    # vocab (llama SPM flavour; ids fed raw in tests)
    tokens = [bytes([i % 256]) if i < 256 else f"tok{i}".encode() for i in range(VOCAB)]
    tokens[0] = b"<unk>"; tokens[1] = b"<s>"; tokens[2] = b"</s>"
    w.add_tokenizer_model("llama")
    w.add_token_list(tokens)
    w.add_token_scores([0.0] * VOCAB)
    w.add_token_types([1] * VOCAB)
    w.add_bos_token_id(1); w.add_eos_token_id(2); w.add_unk_token_id(0); w.add_pad_token_id(2)
    w.add_add_bos_token(False)

    w.add_tensor("token_embd.weight", r(VOCAB, NE))
    w.add_tensor("output_norm.weight", np.ones(NE, dtype=np.float32))
    w.add_tensor("output.weight", r(VOCAB, NE))
    for l in range(NL):
        p = f"blk.{l}."
        w.add_tensor(p + "attn_norm.weight", np.ones(NE, dtype=np.float32))
        w.add_tensor(p + "attn_q.weight", r(NH * HD, NE))
        w.add_tensor(p + "attn_k.weight", r(NKV * HD, NE))
        w.add_tensor(p + "attn_v.weight", r(NKV * HD, NE))
        w.add_tensor(p + "attn_output.weight", r(NE, NH * HD))
        w.add_tensor(p + "ffn_norm.weight", np.ones(NE, dtype=np.float32))
        w.add_tensor(p + "ffn_gate.weight", r(FF, NE))
        w.add_tensor(p + "ffn_down.weight", r(NE, FF))
        w.add_tensor(p + "ffn_up.weight", r(FF, NE))
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    w.write_header_to_file(); w.write_kv_data_to_file(); w.write_tensors_to_file()
    w.close()
    sz = pathlib.Path(out).stat().st_size
    print(f"wrote {out} ({sz/1e6:.1f} MB) layers={NL} kv_dim={NKV*HD} vocab={VOCAB}")


if __name__ == "__main__":
    main()
